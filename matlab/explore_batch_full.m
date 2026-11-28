function explore_batch_full(jobs_json, worker, nworkers)
%EXPLORE_BATCH_FULL Copy of explore_batch.m that writes every map at full size (no 520 px
% preview) and latent images as PNG. Used for the 25-minute talk's figures (results/talk25/).
%EXPLORE_BATCH Fuse, record intermediates and score, all in MATLAB with the authors' code.
% Used by the dashboard explorer, the hyperparameter sweeps and the live demo
% (scripts/explore.py writes the job file; run one process per worker):
%
%   matlab -batch "addpath('matlab'); explore_batch('jobs.json', 1, 3)"
%
% jobs.json is an array of objects:
%   id            unique job id (also the output folder name under out)
%   method        'mertens' | 'spd_robust' | 'spd_baseline' | 'external' | 'inputs'
%   params        object of method parameters (mertens_steps names, or spd_mef names:
%                 p, gSig, lSig, wSize, stepSize, exposureThres, consistencyThres,
%                 structureThres); empty or missing = the authors' defaults
%   inputs        exposure paths, darkest first (repo-relative or absolute)
%   fused         for 'external': an existing fused image to score
%   out           output folder (repo-relative or absolute)
%   intermediates true: write map previews to <out>/maps and their scales to result.json
%   metrics       subset of {'mef_ssim', 'mef_ssimd'} to score
%   keep_fused    false: delete fused.png after scoring (sweeps), default true
%
% Methods: 'mertens' is mertens_steps (the authors' exposure_fusion at defaults);
% 'spd_robust' / 'spd_baseline' are the authors' unchanged spd_mef through the
% instrumented copy (spd_instrumented.m; baseline disables patch replacement).
% Fused results are clipped to [0, 1] and quantised to RGB8 (fused.png), which is the
% image every metric scores: rgb2gray of it, against rgb2gray of the 8-bit inputs, with
% the official MEFB (mef_ms_ssim) or MEF-SSIMd (mef_ms_ssim_d, inputs reordered by
% luminance as its demo does) code at their defaults, exactly as mef_metrics_batch.m.
% A job whose result.json already has every requested score is skipped (resume).
if nargin < 2, worker = 1; end
if nargin < 3, nworkers = 1; end
if ischar(worker), worker = str2double(worker); end
if ischar(nworkers), nworkers = str2double(nworkers); end
root = fileparts(fileparts(mfilename('fullpath')));
paths = path_sets(root);
jobs = jsondecode(fileread(jobs_json));
if isstruct(jobs), jobs = num2cell(jobs); end
for j = 1:numel(jobs)
    if mod(j - 1, nworkers) ~= worker - 1, continue; end
    job = jobs{j};
    try
        run_job(job, root, paths);
    catch err
        out = absolute(root, job.out);
        if ~exist(out, 'dir'), mkdir(out); end
        write_json(fullfile(out, 'error.json'), struct('id', job.id, ...
            'message', err.message, 'stack', err.getReport('basic')));
        fprintf('FAILED %s: %s\n', job.id, err.message);
    end
end
fclose(fopen(sprintf('%s.worker%d.done', jobs_json, worker), 'w'));
end

function run_job(job, root, paths)
out = absolute(root, job.out);
if ~exist(out, 'dir'), mkdir(out); end
result_file = fullfile(out, 'result.json');
metrics = field(job, 'metrics', {});
if ischar(metrics), metrics = {metrics}; end
result = struct();
if exist(result_file, 'file')
    result = jsondecode(fileread(result_file));
    if all(cellfun(@(m) isfield(result, 'scores') && isfield(result.scores, m), metrics)) ...
            && (~strcmp(job.method, 'inputs') || isfield(result, 'previews'))
        return
    end
end
inputs = cellfun(@(p) absolute(root, p), cellstr(job.inputs), 'UniformOutput', false);
if strcmp(job.method, 'inputs')
    result = write_input_previews(inputs, out);
    result.id = job.id;
    write_json(result_file, result);
    return
end
fused_png = fullfile(out, 'fused.png');
if strcmp(job.method, 'external')
    fused_png = absolute(root, job.fused);
end
if ~isfield(result, 'id')
    result = struct('id', job.id, 'method', job.method);
    if ~strcmp(job.method, 'external')
        set_paths(paths, 'fusion');
        I = read_stack(inputs);
        prm = field(job, 'params', struct());
        if isempty(prm), prm = struct(); end
        begin = tic;
        switch job.method
            case 'mertens'
                [R, info] = mertens_steps(I, prm);
            case {'spd_robust', 'spd_baseline'}
                args = spd_args(prm);
                [R, info] = m3_instrumented(I, args{:}, 'm3Baseline', ...
                    strcmp(job.method, 'spd_baseline'));
            otherwise
                error('explore_batch:method', 'unknown method %s', job.method);
        end
        result.fusion_seconds = toc(begin);
        R = min(max(R, 0), 1);
        imwrite(uint8(round(R * 255)), fused_png);
        imwrite(preview(R, 1600), fullfile(out, 'fused.jpg'), 'Quality', 92);
        result.params = prm;
        result.size = [size(I, 1), size(I, 2), size(I, 4)];
        result.diagnostics = diagnostics(R);
        if field(job, 'intermediates', false)
            if strcmp(job.method, 'mertens')
                result.steps = mertens_maps(info, out);
            else
                result.steps = spd_maps(info, I, out);
            end
        elseif ~strcmp(job.method, 'mertens')
            result.steps = spd_summary(info);
        end
    end
end
if ~isfield(result, 'scores'), result.scores = struct(); end
for m = 1:numel(metrics)
    name = metrics{m};
    if isfield(result.scores, name), continue; end
    set_paths(paths, name);
    begin = tic;
    value = score(inputs, fused_png, name);
    if ~isreal(value)
        % The official multi-scale product can turn complex for very poor images
        % (a negative contrast term raised to a fractional power). Keep the real part
        % and flag it, so the sweep tables can show and exclude it.
        result.([name '_complex_imag']) = imag(value);
        value = real(value);
    end
    result.scores.(name) = value;
    result.([name '_seconds']) = toc(begin);
end
write_json(result_file, result);
if ~field(job, 'keep_fused', true) && ~strcmp(job.method, 'external')
    delete(fused_png);
end
end

% ---------------------------------------------------------------- paths
function paths = path_sets(root)
spd_instrumented(root);  % writes external/m3_instrumented and adds the author folders
spd = fullfile(root, 'external', 'spd-mef', 'SPD-MEF');
paths.fusion = {fullfile(root, 'external', 'exposure-fusion'), spd, ...
    fullfile(spd, 'support functions'), fullfile(root, 'external', 'm3_instrumented')};
paths.mef_ssim = {fullfile(root, 'external', 'MEFB', 'metrics')};
ssimd = fullfile(root, 'external', 'MEF-SSIMd');
paths.mef_ssimd = {ssimd, fullfile(ssimd, 'support functions')};
addpath(fullfile(root, 'matlab'));
end

function set_paths(paths, which)
persistent current
if strcmp(current, which), return; end
for name = {'fusion', 'mef_ssim', 'mef_ssimd'}
    folders = paths.(name{1});
    on = strsplit(path, pathsep);
    present = folders(ismember(folders, on));
    if ~isempty(present), rmpath(present{:}); end
end
addpath(paths.(which){:});
current = which;
end

% ---------------------------------------------------------------- fusion helpers
function args = spd_args(prm)
names = {'p', 'gSig', 'lSig', 'wSize', 'stepSize', 'exposureThres', ...
    'consistencyThres', 'structureThres', 'C'};
args = {};
for i = 1:numel(names)
    if isfield(prm, names{i}) && ~isempty(prm.(names{i}))
        args = [args, names(i), {prm.(names{i})}]; %#ok<AGROW>
    end
end
end

function I = read_stack(paths)
first = imread(paths{1});
I = zeros([size(first, 1) size(first, 2) 3 numel(paths)]);
for k = 1:numel(paths)
    im = imread(paths{k});
    if ndims(im) == 2, im = repmat(im, [1 1 3]); end
    I(:, :, :, k) = double(im) / 255;
end
end

function d = diagnostics(R)
grey = rgb2gray(R);
d = struct('mean_intensity', mean(grey(:)), 'std_intensity', std(grey(:)), ...
    'near_black', mean(grey(:) <= 0.02), 'near_white', mean(grey(:) >= 0.98), ...
    'laplacian_variance', var(reshape(imfilter(grey, [0 1 0; 1 -4 1; 0 1 0], ...
    'replicate'), [], 1)));
end

% ---------------------------------------------------------------- scoring
function s = score(inputs, fused_png, metric)
colour = [];
for k = 1:numel(inputs)
    im = imread(inputs{k});
    if size(im, 3) == 1, im = cat(3, im, im, im); end
    if ~isa(im, 'uint8'), error('inputs must be 8-bit'); end
    if isempty(colour)
        colour = zeros(size(im, 1), size(im, 2), 3, numel(inputs), 'uint8');
    end
    colour(:, :, :, k) = im;
end
if strcmp(metric, 'mef_ssimd'), colour = uint8(reorderByLum(colour)); end
seq = zeros(size(colour, 1), size(colour, 2), numel(inputs));
for k = 1:numel(inputs)
    seq(:, :, k) = rgb2gray(squeeze(colour(:, :, :, k)));
end
fused = imread(fused_png);
if size(fused, 3) == 3, fused = rgb2gray(fused); end
fused = double(fused);
if any(size(fused) ~= size(seq(:, :, 1))), error('fused image and inputs differ in size'); end
if strcmp(metric, 'mef_ssim')
    s = mef_ms_ssim(seq, fused);
else
    s = mef_ms_ssim_d(seq, fused);
end
end

% ---------------------------------------------------------------- previews
function result = write_input_previews(inputs, out)
names = cell(1, numel(inputs));
lumas = zeros(1, numel(inputs));
for k = 1:numel(inputs)
    im = double(imread(inputs{k})) / 255;
    if size(im, 3) == 1, im = repmat(im, [1 1 3]); end
    names{k} = sprintf('input_%02d.jpg', k - 1);
    imwrite(preview(im, 1280), fullfile(out, names{k}), 'Quality', 90);
    g = rgb2gray(im);
    lumas(k) = mean(g(:));
end
result = struct('previews', {names}, 'mean_luma', lumas, ...
    'size', [size(im, 1), size(im, 2), numel(inputs)]);
end

function P = preview(im, longest)
scale = min(1, longest / max(size(im, 1), size(im, 2)));
P = im;
if scale < 1, P = imresize(im, scale, 'bilinear', 'Antialiasing', true); end
P = min(max(P, 0), 1);
end

function scale = save_map(M, file, kind, scale)
% kind: 'unit' (fixed 0..1), 'auto' (0..99.5th percentile), 'mask', 'signed' (0 = mid
% grey). All greyscale, white = high.
if nargin < 4 || isempty(scale)
    switch kind
        case {'unit', 'mask'}, scale = 1;
        case 'auto', scale = max(prctile(M(:), 99.5), eps);
        case 'signed', scale = max(prctile(abs(M(:)), 99.5), eps);
    end
end
P = preview(M, 1e6);
if strcmp(kind, 'mask')
    imwrite(uint8(round(min(max(P, 0), 1) * 255)), file);
elseif strcmp(kind, 'signed')
    imwrite(min(max(0.5 + 0.5 * P / scale, 0), 1), file);
else
    imwrite(uint8(round(min(max(P / scale, 0), 1) * 255)), file);
end
end

function steps = mertens_maps(info, out)
maps = fullfile(out, 'maps');
if ~exist(maps, 'dir'), mkdir(maps); end
N = size(info.W, 3);
cscale = max(prctile(info.C(:), 99.5), eps);
for k = 1:N
    save_map(info.C(:, :, k), fullfile(maps, sprintf('contrast_%02d.png', k - 1)), 'auto', cscale);
    save_map(info.S(:, :, k), fullfile(maps, sprintf('saturation_%02d.png', k - 1)), 'unit', 0.5);
    save_map(info.E(:, :, k), fullfile(maps, sprintf('exposedness_%02d.png', k - 1)), 'unit');
    save_map(info.W(:, :, k), fullfile(maps, sprintf('weight_%02d.png', k - 1)), 'unit');
end
levels = min(info.nlev - 1, 5);
for l = 1:levels
    save_map(info.pyr{l}, fullfile(maps, sprintf('laplacian_%02d.png', l - 1)), 'signed');
end
imwrite(preview(min(max(info.pyr{end}, 0), 1), 1e6), fullfile(maps, 'residual.png'));
w = reshape(info.W, [], N);
steps = struct('nlev', info.nlev, 'contrast_scale', cscale, 'saturation_scale', 0.5, ...
    'laplacian_levels_shown', levels, 'mean_weight', mean(w, 1), ...
    'dominant_share', histcounts(max_index(w), 0.5:1:N + 0.5) / size(w, 1));
end

function idx = max_index(w)
[~, idx] = max(w, [], 2);
end

function steps = spd_summary(info)
K = size(info.structural, 3);
c = info.consistency(:, :, 1:K);
steps = struct('reference_index', info.reference_index - 1, ...
    'rejected_fraction', squeeze(1 - mean(mean(c, 1), 2))', ...
    'structure_rejected', squeeze(1 - mean(mean(info.structural, 1), 2))', ...
    'intensity_rejected', squeeze(1 - mean(mean(info.intensity, 1), 2))');
end

function steps = spd_maps(info, I, out)
maps = fullfile(out, 'maps');
if ~exist(maps, 'dir'), mkdir(maps); end
steps = spd_summary(info);
K = size(I, 4);
sscale = max(prctile(info.strength(:), 99.5), eps);
count = 0;
for k = 1:K
    tag = sprintf('%02d', k - 1);
    save_map(info.local_mean(:, :, k), fullfile(maps, ['mean_' tag '.png']), 'unit');
    save_map(info.strength(:, :, k), fullfile(maps, ['strength_' tag '.png']), 'auto', sscale);
    save_map(info.structural(:, :, k), fullfile(maps, ['structure_ok_' tag '.png']), 'mask');
    save_map(info.intensity(:, :, k), fullfile(maps, ['intensity_ok_' tag '.png']), 'mask');
    save_map(info.consistency(:, :, k), fullfile(maps, ['consistent_' tag '.png']), 'mask');
    save_map(info.mean_weights(:, :, k), fullfile(maps, ['mean_weight_' tag '.png']), 'unit');
    save_map(info.structure_weights(:, :, k), fullfile(maps, ['structure_weight_' tag '.png']), 'unit');
    if k ~= info.reference_index
        count = count + 1;
        latent = info.extended(:, :, :, K + count);
        imwrite(preview(latent, 1e6), fullfile(maps, ['latent_' tag '.png']));
    end
end
steps.strength_scale = sscale;
steps.grid = [size(info.local_mean, 1), size(info.local_mean, 2)];
end

% ---------------------------------------------------------------- utilities
function v = field(s, name, default)
if isfield(s, name) && ~isempty(s.(name)), v = s.(name); else, v = default; end
end

function p = absolute(root, p)
if ~(startsWith(p, '/') || ~isempty(regexp(p, '^[A-Za-z]:', 'once')))
    p = fullfile(root, p);
end
end

function write_json(file, value)
fid = fopen(file, 'w');
fwrite(fid, jsonencode(value, 'PrettyPrint', true));
fclose(fid);
end
