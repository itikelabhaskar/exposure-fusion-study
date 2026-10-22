function live_demo(folder, varargin)
%LIVE_DEMO Fuse an exposure bracket live with Mertens and SPD-MEF and show every step.
% For the presentation: take 3 photos of the same scene at different exposures (phone:
% lock focus, use exposure compensation -2, 0, +2 EV, or AEB on a camera), copy them into
% a folder, then from the repository root:
%
%   addpath('matlab'); live_demo('path/to/folder')            % your photos
%   addpath('matlab'); live_demo('demo')                       % the authors' house sequence
%   addpath('matlab'); live_demo('path', 'MaxSide', 800, 'Save', 'out_folder')
%
% Options: 'MaxSide' (default 900 px; keeps SPD-MEF to a few seconds), 'Save' (folder for
% PNGs of every figure and the fused images), 'Score' (true: also print MEF-SSIM, a few
% seconds more). Photos are sorted darkest first automatically. Everything runs the
% authors' own MATLAB code: mertens_steps (= exposure_fusion at defaults) and spd_mef via
% the instrumented copy (spd_instrumented.m), robust and baseline.
%
% Figures: 1 inputs; 2 Mertens cues and weights; 3 SPD-MEF reference, rejected patches and
% synthetic replacements; 4 results side by side (Mertens | SPD baseline | SPD robust).
p = inputParser;
addParameter(p, 'MaxSide', 900);
addParameter(p, 'Save', '');
addParameter(p, 'Score', true);
parse(p, varargin{:});
opt = p.Results;
root = fileparts(fileparts(mfilename('fullpath')));
addpath(fullfile(root, 'external', 'exposure-fusion'));
spd_instrumented(root);

if strcmp(folder, 'demo'), folder = fullfile(root, 'external', 'exposure-fusion', 'house'); end
files = [dir(fullfile(folder, '*.jpg')); dir(fullfile(folder, '*.JPG')); dir(fullfile(folder, '*.jpeg')); ...
    dir(fullfile(folder, '*.png')); dir(fullfile(folder, '*.PNG')); dir(fullfile(folder, '*.tif'))];
assert(numel(files) >= 2, 'live_demo: need at least two images in %s', folder);
fprintf('Loading %d photos from %s\n', numel(files), folder);
first = imread(fullfile(folder, files(1).name));
scale = min(1, opt.MaxSide / max(size(first, 1), size(first, 2)));
for k = 1:numel(files)
    im = im2double(imread(fullfile(folder, files(k).name)));
    if size(im, 3) == 1, im = repmat(im, [1 1 3]); end
    im = imresize(im, scale, 'bicubic');
    if k == 1, I = zeros([size(im) numel(files)]); end
    assert(isequal(size(im), size(I(:, :, :, 1))), 'live_demo: all photos must have the same size');
    I(:, :, :, k) = min(max(im, 0), 1);
end
luma = squeeze(mean(mean(mean(I, 1), 2), 3));
[luma, order] = sort(luma);
I = I(:, :, :, order);
files = files(order);
K = size(I, 4);
fprintf('Size %d x %d, %d exposures, mean brightness %s\n', size(I, 1), size(I, 2), K, mat2str(luma', 2));

% ---- fuse
tic; [Rm, info] = mertens_steps(I, struct()); tm = toc;
Rm = min(max(Rm, 0), 1);
tic; [Rr, spd] = m3_instrumented(I); tr = toc;
tic; Rb = m3_instrumented(I, 'm3Baseline', true); tb = toc;
fprintf('Mertens %.2f s | SPD-MEF baseline %.2f s | SPD-MEF robust %.2f s\n', tm, tb, tr);
ref = spd.reference_index;
rejected = 1 - squeeze(mean(mean(spd.consistency(:, :, 1:K), 1), 2));
for k = 1:K
    if k == ref
        fprintf('  exposure %d: reference\n', k);
    else
        fprintf('  exposure %d: %.1f%% of patches replaced by the synthetic exposure\n', k, 100 * rejected(k));
    end
end

% ---- figures
names = arrayfun(@(k) sprintf('Exposure %d (mean %.2f)', k, luma(k)), 1:K, 'UniformOutput', false);
f1 = figure('Name', '1 Inputs', 'Color', 'w');
t = tiledlayout(f1, 1, K, 'TileSpacing', 'compact', 'Padding', 'compact');
for k = 1:K, nexttile(t); imshow(I(:, :, :, k)); title(names{k}); end
title(t, 'Input bracket, darkest first');

f2 = figure('Name', '2 Mertens: cues and weights', 'Color', 'w');
t = tiledlayout(f2, K, 5, 'TileSpacing', 'compact', 'Padding', 'compact');
cmax = prctile(info.C(:), 99.5);
for k = 1:K
    nexttile(t); imshow(I(:, :, :, k)); title(names{k});
    nexttile(t); imshow(info.C(:, :, k) / cmax); title('contrast');
    nexttile(t); imshow(info.S(:, :, k) / 0.5); title('saturation');
    nexttile(t); imshow(info.E(:, :, k)); title('well-exposedness');
    nexttile(t); imshow(info.W(:, :, k)); title('weight');
end
title(t, 'Mertens: three cues per pixel, multiplied and normalised (white = high)');

f3 = figure('Name', '3 SPD-MEF: consistency', 'Color', 'w');
t = tiledlayout(f3, K, 4, 'TileSpacing', 'compact', 'Padding', 'compact');
count = 0;
for k = 1:K
    nexttile(t); imshow(I(:, :, :, k)); title(names{k});
    if k == ref
        nexttile(t); axis off; text(0.1, 0.5, 'reference exposure', 'FontSize', 12);
        nexttile(t); axis off; nexttile(t); axis off;
        continue
    end
    count = count + 1;
    nexttile(t); imshow(spd.structural(:, :, k)); title('structure agrees');
    nexttile(t); imshow(spd.consistency(:, :, k)); title(sprintf('kept (%.0f%% replaced)', 100 * rejected(k)));
    nexttile(t); imshow(spd.extended(:, :, :, K + count)); title('synthetic replacement');
end
title(t, sprintf('SPD-MEF robust: patches that disagree with exposure %d are replaced', ref));

f4 = figure('Name', '4 Results', 'Color', 'w');
t = tiledlayout(f4, 1, 3, 'TileSpacing', 'compact', 'Padding', 'compact');
labels = {sprintf('Mertens (%.2f s)', tm), sprintf('SPD-MEF baseline (%.2f s)', tb), sprintf('SPD-MEF robust (%.2f s)', tr)};
results = {Rm, Rb, Rr};
if opt.Score
    addpath(fullfile(root, 'external', 'MEFB', 'metrics'));
    seq = zeros(size(I, 1), size(I, 2), K);
    for k = 1:K, seq(:, :, k) = rgb2gray(im2uint8(I(:, :, :, k))); end
    for j = 1:3
        q = mef_ms_ssim(seq, double(rgb2gray(im2uint8(results{j}))));
        labels{j} = sprintf('%s, MEF-SSIM %.3f', labels{j}, q);
    end
end
for j = 1:3, nexttile(t); imshow(results{j}); title(labels{j}); end
linkaxes(findobj(f4, 'Type', 'axes'));
title(t, 'Results (zoom one, all follow)');
fprintf('%s\n', labels{:});

if ~isempty(opt.Save)
    if ~exist(opt.Save, 'dir'), mkdir(opt.Save); end
    figs = {f1, f2, f3, f4};
    for j = 1:4, exportgraphics(figs{j}, fullfile(opt.Save, sprintf('figure%d.png', j)), 'Resolution', 150); end
    imwrite(Rm, fullfile(opt.Save, 'mertens.png'));
    imwrite(Rb, fullfile(opt.Save, 'spd_baseline.png'));
    imwrite(Rr, fullfile(opt.Save, 'spd_robust.png'));
    fprintf('Saved to %s\n', opt.Save);
end
end
