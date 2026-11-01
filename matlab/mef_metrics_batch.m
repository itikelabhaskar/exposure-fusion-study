function mef_metrics_batch(jobs_csv, out_csv, metric)
% Score fused images with the official MEF-SSIM or MEF-SSIMd code. Driven by Python
% (mef.metrics.bridge); runs unchanged in MATLAB and, with labelled shims, in Octave.
%
%   jobs_csv: header "id,fused,inputs,resize"; inputs are '|'-separated paths (any
%             order); resize is empty or "H W": inputs are then imresize'd (bicubic,
%             the toolbox default) to H x W before grey conversion. DeghostingIQA's
%             fused images for large scenes were made this way (manifest notes).
%             Octave's imresize does not antialias, so it differs from MATLAB there.
%   out_csv:  header "id,score,seconds,error"; one row per job, written as it finishes.
%             An empty <out_csv>.done is created once every row is written.
%   metric:   'mef_ssim'  - MEFB's metricsMEF_SSIM pipeline, generalised to K inputs:
%                           rgb2gray(uint8) per input, double(rgb2gray(fused)),
%                           mef_ms_ssim with its defaults (3 scales, K = 0.03).
%             'mef_ssimd' - MEF-SSIMd demo.m pipeline: reorderByLum on colour,
%                           rgb2gray per input and fused, mef_ms_ssim_d defaults.
%
% Octave: pkg image; matlab/octave_compat supplies imhistmatch (approximate) and a
% patched copy of MEF-SSIMd's generate_intermediate.m using MATLAB's disk footprint.
root = fileparts(fileparts(mfilename('fullpath')));
is_octave = exist('OCTAVE_VERSION', 'builtin') ~= 0;
if is_octave
    pkg load image;
    addpath(fullfile(root, 'matlab', 'octave_compat'), '-begin');
end
switch metric
    case 'mef_ssim'
        addpath(fullfile(root, 'external', 'MEFB', 'metrics'));
    case 'mef_ssimd'
        ssimd = fullfile(root, 'external', 'MEF-SSIMd');
        addpath(ssimd); addpath(fullfile(ssimd, 'support functions'));
        if is_octave
            addpath(patched_ssimd(root, ssimd), '-begin');
        end
    otherwise
        error('unknown metric %s', metric);
end

jobs = read_jobs(jobs_csv);
fid = fopen(out_csv, 'w');
fprintf(fid, 'id,score,seconds,error\n');
for j = 1:numel(jobs)
    t = tic;
    try
        seq = load_sequence(jobs(j).inputs, strcmp(metric, 'mef_ssimd'), jobs(j).resize);
        fused = imread(jobs(j).fused);
        if size(fused, 3) == 3, fused = rgb2gray(fused); end
        fused = double(fused);
        if any(size(fused) ~= size(seq(:, :, 1)))
            error('fused image and inputs differ in size');
        end
        if strcmp(metric, 'mef_ssim')
            score = mef_ms_ssim(seq, fused);
        else
            score = mef_ms_ssim_d(seq, fused);
        end
        fprintf(fid, '%s,%.10f,%.3f,\n', jobs(j).id, score, toc(t));
    catch err
        msg = strrep(strrep(err.message, ',', ';'), sprintf('\n'), ' ');
        fprintf(fid, '%s,NaN,%.3f,%s\n', jobs(j).id, toc(t), msg);
    end
    fflush_portable(fid);
end
fclose(fid);
% Completion marker: the bridge trusts this, not the exit code (see bridge.score).
fid = fopen([out_csv '.done'], 'w'); fclose(fid);
end

function seq = load_sequence(paths, reorder, resize)
% Grayscale [0,255] stack (H, W, K) exactly as MEFB / MEF-SSIMd build it.
if isempty(resize)
    first = imread(paths{1});
    resize = [size(first, 1), size(first, 2)];
end
colour = zeros(resize(1), resize(2), 3, numel(paths), 'uint8');
for k = 1:numel(paths)
    im = imread(paths{k});
    if size(im, 3) == 1, im = cat(3, im, im, im); end
    if ~isa(im, 'uint8'), error('inputs must be 8-bit'); end
    if size(im, 1) ~= resize(1) || size(im, 2) ~= resize(2)
        im = imresize(im, resize);
    end
    colour(:, :, :, k) = im;
end
if reorder
    colour = uint8(reorderByLum(colour));
end
seq = zeros(size(colour, 1), size(colour, 2), numel(paths));
for k = 1:numel(paths)
    seq(:, :, k) = rgb2gray(squeeze(colour(:, :, :, k)));
end
end

function jobs = read_jobs(path)
text = fileread(path);
lines = regexp(text, '\r?\n', 'split');
jobs = struct('id', {}, 'fused', {}, 'inputs', {}, 'resize', {});
for i = 2:numel(lines)
    if isempty(strtrim(lines{i})), continue; end
    parts = regexp(lines{i}, ',', 'split');
    resize = [];
    if numel(parts) >= 4 && ~isempty(strtrim(parts{4}))
        resize = sscanf(parts{4}, '%d %d')';
    end
    jobs(end + 1) = struct('id', parts{1}, 'fused', parts{2}, ...
        'inputs', {regexp(parts{3}, '\|', 'split')}, 'resize', resize); %#ok<AGROW>
end
end

function folder = patched_ssimd(root, ssimd)
% Copy generate_intermediate.m with its one strel('disk') call replaced by MATLAB's
% footprint. Written to ignored external/; the upstream checkout is never modified.
folder = fullfile(root, 'external', 'mef-ssimd-octave');
if ~exist(folder, 'dir'), mkdir(folder); end
src = fileread(fullfile(ssimd, 'support functions', 'generate_intermediate.m'));
before = 'se = strel(''disk'',wSize);';
assert(numel(strfind(src, before)) == 1, 'MEF-SSIMd patch anchor not unique');
src = strrep(src, before, 'se = strel(''arbitrary'',matlab_disk_nhood(wSize));');
fid = fopen(fullfile(folder, 'generate_intermediate.m'), 'w');
fwrite(fid, src); fclose(fid);
end

function fflush_portable(fid)
if exist('OCTAVE_VERSION', 'builtin') ~= 0, fflush(fid); end
end
