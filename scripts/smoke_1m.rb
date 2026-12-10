# Through eval_ruby, set the local variable smoke_image_path to a fresh PNG path.
require 'json'
require 'tmpdir'
model = Sketchup.active_model
unless model && model.path.empty? && !model.modified? &&
       model.active_path.nil? && model.entities.length <= 1
  raise 'SMOKE_REQUIRES_BLANK'
end
raise 'SMOKE_PATH_EXISTS' if File.exist?(smoke_image_path) || File.symlink?(smoke_image_path)

view = model.active_view
old = view.camera
saved = Sketchup::Camera.new(old.eye, old.target, old.up, old.perspective?)
saved.aspect_ratio = old.aspect_ratio
if old.perspective?
  saved.fov = old.fov
else
  saved.height = old.height
end
before = model.entities.to_a
was_modified = model.modified?
meter = 1.0.m
group = nil
report = nil
model.start_operation('Urban CAD network read/write test', true)
begin
  group = model.entities.add_group
  group.name = 'Urban CAD smoke probe'
  face = group.entities.add_face([0, 0, 0], [meter, 0, 0], [meter, meter, 0], [0, meter, 0])
  raise 'SMOKE_FACE' unless face
  face.reverse! if face.normal.z < 0
  face.pushpull(meter)
  raise 'SMOKE_SOLID' unless group.manifold?
  box = group.bounds
  dimensions = [box.width, box.height, box.depth].map { |length| length.to_f / meter.to_f }
  volume = group.volume.to_f / meter.to_f**3
  view.zoom(group)
  view.refresh
  Dir.mktmpdir('.urban-smoke-', File.dirname(smoke_image_path)) do |temp|
    rendered = File.join(temp, 'smoke.png')
    ok = view.write_image(filename: rendered, width: 1000, height: 700, antialias: true)
    raise 'SMOKE_IMAGE' unless ok && File.size?(rendered)
    File.open(smoke_image_path, 'wbx') { |output| IO.copy_stream(rendered, output) }
  end
  report = {sketchup_version: Sketchup.version, dimensions_m: dimensions, volume_m3: volume}
ensure
  model.abort_operation
  view.camera = saved
  view.refresh
end
report[:cleanup] = !group.valid? && (model.entities.to_a - before).empty?
report[:modified_unchanged] = (model.modified? == was_modified)
report.to_json
