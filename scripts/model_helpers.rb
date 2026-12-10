# SketchUp Ruby helpers. Loading this file alone does not change the active document.
require 'fileutils'
require 'tmpdir'

module UrbanCadToSu
  module_function

  def point_m(coords)
    Geom::Point3d.new(*coords.map { |value| Float(value).m })
  end

  def volume_from_polygon(entities, xy_m, level_m, height_m)
    raise ArgumentError, 'Positive height required' unless height_m.positive?
    face = entities.add_face(xy_m.map { |x, y| point_m([x, y, level_m]) })
    raise 'Check the closed footprint before extrusion' unless face
    raise 'Floor face must be horizontal' if face.normal.z.abs < 0.999
    face.reverse! if face.normal.z < 0
    face.pushpull(height_m.m)
  end

  def arc_from_bulge(start_xy, end_xy, bulge, tolerance_m)
    x0, y0 = start_xy.map { |n| Float(n) }
    x1, y1 = end_xy.map { |n| Float(n) }
    b, tol = Float(bulge), Float(tolerance_m)
    dx, dy = x1 - x0, y1 - y0
    chord = Math.hypot(dx, dy)
    unless [x0, y0, x1, y1, b, tol].all?(&:finite?) && chord > 0 && b != 0 && tol > 0
      raise ArgumentError, 'Need distinct arc endpoints, finite nonzero bulge and positive tolerance'
    end

    # DXF bulge is tan(signed included angle / 4). The signs control which side is convex.
    offset = chord * (1.0 / b - b) / 4.0
    cx = (x0 + x1) / 2.0 - dy * offset / chord
    cy = (y0 + y1) / 2.0 + dx * offset / chord
    radius = Math.hypot(x0 - cx, y0 - cy)
    sweep = 4.0 * Math.atan(b)
    raise ArgumentError, 'Non-finite radius' unless radius.finite? && radius > 0
    step = [2 * Math.acos([[-1.0, 1.0 - tol / radius].max, 1.0].min), Math::PI / 8].min
    raise ArgumentError, 'Chord tolerance is below numerical resolution' unless step > 0
    count = [(sweep.abs / step).ceil, 2].max
    raise ArgumentError, 'Segment budget exceeded. Choose a documented chord tolerance.' if count > 512
    { center: [cx, cy], radius: radius, sweep: sweep, segments: count }
  end

  def add_bulge_arc(entities, start_xy, end_xy, bulge, elevation_m, tolerance_m)
    return entities.add_line(point_m([*start_xy, elevation_m]), point_m([*end_xy, elevation_m])) if bulge.zero?
    arc = arc_from_bulge(start_xy, end_xy, bulge, tolerance_m)
    center = point_m([*arc[:center], elevation_m])
    xaxis = center.vector_to(point_m([*start_xy, elevation_m]))
    normal = Geom::Vector3d.new(0, 0, arc[:sweep].positive? ? 1 : -1)
    edges = entities.add_arc(center, xaxis, normal, arc[:radius].m, 0, arc[:sweep].abs, arc[:segments])
    unless edges && edges.first && edges.first.curve.is_a?(Sketchup::ArcCurve)
      raise 'Expected native SketchUp ArcCurve'
    end
    edges
  end

  def quality_report(spans, tolerance_m)
    raise ArgumentError, 'Provide at least two independent control spans' if spans.length < 2
    spans.map do |span|
      start_point = span.fetch(:imported_start)
      finish_point = span.fetch(:imported_end)
      expected = Float(span.fetch(:expected_m))
      measured = start_point.distance(finish_point).to_m
      error = (measured - expected).abs
      { id: span.fetch(:id), expected_m: expected, measured_m: measured,
        absolute_error_m: error, pass: error <= tolerance_m }
    end
  end

  def display_settings(model, solar)
    options = model.rendering_options
    desired = {
      'RenderMode' => 6, 'Texture' => true, 'DrawDepthQue' => false,
      'DrawSilhouettes' => false, 'DrawProfilesOnly' => false, 'SilhouetteWidth' => 1,
      'JitterEdges' => false, 'ExtendLines' => false, 'DrawHorizon' => true,
      'DrawGround' => false, 'SkyColor' => Sketchup::Color.new(185, 207, 227),
      'AmbientOcclusion' => true, 'AmbientOcclusionIntensity' => 0.40,
      'AmbientOcclusionDistance' => 0.40.m.to_f
    }
    supported = options.keys
    desired.each { |key, value| options[key] = value if supported.include?(key) }
    info = model.shadow_info
    info['Latitude'] = solar.fetch(:latitude)
    info['Longitude'] = solar.fetch(:longitude)
    offset_hours = Float(solar.fetch(:utc_offset_hours))
    info['TZOffset'] = offset_hours
    info['NorthAngle'] = solar.fetch(:north_angle_degrees, 0.0)
    info['DaylightSavings'] = solar.fetch(:daylight_savings, false)
    local = solar.fetch(:civil_time).getlocal((offset_hours * 3600).round)
    # SketchUp desktop expects site wall-clock fields in the Ruby Time sent here.
    # Compare the sun vector and the Shadows panel on the actual application.
    info['ShadowTime'] = Time.utc(local.year, local.month, local.day, local.hour, local.min, local.sec)
    info['DisplayShadows'] = true
    info['UseSunForAllShading'] = true
    skipped = desired.keys - supported
    { unsupported_render_options: skipped, requested_civil_time: local.to_s,
      shadow_time_readback: info['ShadowTime'].to_s, sun: info['SunDirection'].to_a }
  end

  def add_scene(model, name, eye_m:, target_m:, up:, perspective:, height_m: nil)
    raise ArgumentError, 'Scene already exists' if model.pages[name]

    camera = Sketchup::Camera.new(point_m(eye_m), point_m(target_m), Geom::Vector3d.new(*up), perspective)
    camera.height = height_m.m if !perspective && height_m
    model.active_view.camera = camera
    model.pages.add(name, PAGE_USE_ALL)
  end

  def export_scene(model, page, target)
    target = File.expand_path(target)
    if File.exist?(target) || File.symlink?(target)
      raise 'Refusing to overwrite an existing render'
    end
    FileUtils.mkdir_p(File.dirname(target))
    settings = model.options['PageOptions']
    original = settings['ShowTransition']
    begin
      settings['ShowTransition'] = false
      model.pages.selected_page = page
      view = model.active_view
      view.camera = page.camera
      view.refresh
      Dir.mktmpdir('.urban-render-', File.dirname(target)) do |temp|
        rendered = File.join(temp, File.basename(target))
        ok = view.write_image(filename: rendered, width: 1920, height: 1080,
                              antialias: true, transparent: false)
        raise 'PNG export failed' unless ok && File.size?(rendered)
        File.open(target, 'wbx') { |output| IO.copy_stream(rendered, output) }
      end
    ensure
      settings['ShowTransition'] = original
    end
    File.basename(target)
  end
end
