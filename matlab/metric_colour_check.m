function metric_colour_check(out_json)
%METRIC_COLOUR_CHECK Do MEF-SSIM / MEF-SSIMd notice colour? (metric-trust analysis)
% For a few fused outputs from the explorer run, scores three versions with the official
% metric code: the output itself; the output fully desaturated (grey replicated to RGB);
% the output with its hue rotated by 120 degrees in YIQ space (luma kept). All three have
% the same luma, so a grey-level metric should score them (almost) the same; the only
% difference is 8-bit rounding of rgb2gray. Writes out_json.
root = fileparts(fileparts(mfilename('fullpath')));
cases = {
    'mefb', 'Balloons', 'mertens', 'mef_ssim';
    'mefb', 'Memorial', 'spd_robust', 'mef_ssim';
    'mefb', 'ArtistPalette', 'spd_baseline', 'mef_ssim';
    'sice', 'P1_8', 'mertens', 'mef_ssim';
    'deghostingiqa', 'Lady', 'spd_robust', 'mef_ssimd';
};
results = struct('dataset', {}, 'scene', {}, 'method', {}, 'metric', {}, 'original', {}, 'grey', {}, 'hue120', {});
for c = 1:size(cases, 1)
    [ds, scene, method, metric] = cases{c, :};
    folder = fullfile(root, 'results', 'explore', 'explorer', ds, scene);
    id = sprintf('%s/%s/%s', ds, scene, method);
    inputs = scene_inputs(root, ds, scene);
    if isempty(inputs) || ~exist(fullfile(folder, method, 'fused.png'), 'file')
        fprintf('skip %s\n', id); continue
    end
    F = im2double(imread(fullfile(folder, method, 'fused.png')));
    G = repmat(rgb2gray(F), [1 1 3]);
    Y = rgb2ntsc(F); t = 2 * pi / 3;
    I = Y(:, :, 2) * cos(t) - Y(:, :, 3) * sin(t); Q = Y(:, :, 2) * sin(t) + Y(:, :, 3) * cos(t);
    H = min(max(ntsc2rgb(cat(3, Y(:, :, 1), I, Q)), 0), 1);
    tmp = tempname; mkdir(tmp);
    files = {fullfile(folder, method, 'fused.png'), fullfile(tmp, 'grey.png'), fullfile(tmp, 'hue.png')};
    imwrite(im2uint8(G), files{2}); imwrite(im2uint8(H), files{3});
    s = zeros(1, 3);
    for v = 1:3, s(v) = score(root, inputs, files{v}, metric); end
    results(end + 1) = struct('dataset', ds, 'scene', scene, 'method', method, 'metric', metric, ...
        'original', s(1), 'grey', s(2), 'hue120', s(3)); %#ok<AGROW>
    fprintf('%s %s: original %.4f grey %.4f hue %.4f\n', id, metric, s);
    rmdir(tmp, 's');
end
fid = fopen(out_json, 'w'); fwrite(fid, jsonencode(results, 'PrettyPrint', true)); fclose(fid);
end

function s = score(root, inputs, fused_png, metric)
if strcmp(metric, 'mef_ssim')
    addpath(fullfile(root, 'external', 'MEFB', 'metrics'));
else
    d = fullfile(root, 'external', 'MEF-SSIMd'); addpath(d); addpath(fullfile(d, 'support functions'));
end
colour = [];
for k = 1:numel(inputs)
    im = imread(inputs{k});
    if isempty(colour), colour = zeros(size(im, 1), size(im, 2), 3, numel(inputs), 'uint8'); end
    colour(:, :, :, k) = im;
end
if strcmp(metric, 'mef_ssimd'), colour = uint8(reorderByLum(colour)); end
seq = zeros(size(colour, 1), size(colour, 2), numel(inputs));
for k = 1:numel(inputs), seq(:, :, k) = rgb2gray(squeeze(colour(:, :, :, k))); end
fused = double(rgb2gray(imread(fused_png)));
if strcmp(metric, 'mef_ssim'), s = mef_ms_ssim(seq, fused); else, s = mef_ms_ssim_d(seq, fused); end
s = real(s);
end

function inputs = scene_inputs(root, ds, scene)
% The exposure files a scene was fused from, darkest first (manifests, as explore.py).
names = struct('mefb', 'mefb', 'sice', 'sice_study', 'deghostingiqa', 'deghostingiqa_study');
m = jsondecode(fileread(fullfile(root, 'Evaluation', 'manifests', [names.(ds) '.json'])));
inputs = {};
for i = 1:numel(m.scenes)
    sc = m.scenes(i); if iscell(m.scenes), sc = m.scenes{i}; end
    if ~strcmp(sc.id, scene), continue, end
    ex = sc.exposures; if ~iscell(ex), ex = num2cell(ex); end
    idx = 1:numel(ex);
    if strcmp(ds, 'sice'), idx = sc.extras.exposure_sets.five' + 1; end
    inputs = cellfun(@(e) fullfile(root, e.path), ex(idx), 'UniformOutput', false);
end
end
