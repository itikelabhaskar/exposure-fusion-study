function qmaps_talk25(root, out)
% Quality maps for the talk: MEF-SSIMd (Campus) and MEF-SSIM (Memorial), loaded and
% scored exactly as matlab/mef_metrics_batch.m does; maps saved as 8-bit PNG (0..1).
addpath(fullfile(root, 'external', 'MEF-SSIMd'));
addpath(fullfile(root, 'external', 'MEF-SSIMd', 'support functions'));
addpath(fullfile(root, 'external', 'MEFB', 'metrics'));
E = fullfile(root, 'results', 'explore', 'explorer');
campus = arrayfun(@(i) fullfile(root, 'data', 'study', 'deghostingiqa', 'Campus', sprintf('%d.png', i)), 0:5, 'UniformOutput', false);
seq = load_sequence(campus, true);
for m = {'mertens', 'spd_baseline', 'spd_robust'}
    f = double(rgb2gray(imread(fullfile(E, 'deghostingiqa', 'Campus', m{1}, 'fused.png'))));
    [Q, qMap] = mef_ms_ssim_d(seq, f);
    save_map(qMap, fullfile(out, ['campus_ssimd_' m{1} '.png']));
    fprintf('campus %s MEF-SSIMd %.4f\n', m{1}, Q);
end
mem = {fullfile(root, 'external', 'MEFB', 'input', 'Memorial', 'Memorial_A.png'), fullfile(root, 'external', 'MEFB', 'input', 'Memorial', 'Memorial_B.png')};
seq = load_sequence(mem, false);
for m = {'spd_baseline', 'spd_robust'}
    f = double(rgb2gray(imread(fullfile(E, 'mefb', 'Memorial', m{1}, 'fused.png'))));
    [Q, ~, qMap] = mef_ms_ssim(seq, f);
    save_map(qMap, fullfile(out, ['memorial_ssim_' m{1} '.png']));
    fprintf('memorial %s MEF-SSIM %.4f\n', m{1}, Q);
end
end

function save_map(q, file)
if iscell(q), q = q{1}; end
imwrite(uint8(round(min(max(q, 0), 1) * 255)), file);
fprintf('%s %dx%d min %.3f\n', file, size(q, 2), size(q, 1), min(q(:)));
end

function seq = load_sequence(paths, reorder)
first = imread(paths{1});
colour = zeros(size(first, 1), size(first, 2), 3, numel(paths), 'uint8');
for k = 1:numel(paths)
    im = imread(paths{k});
    if size(im, 3) == 1, im = cat(3, im, im, im); end
    colour(:, :, :, k) = im;
end
if reorder, colour = uint8(reorderByLum(colour)); end
seq = zeros(size(colour, 1), size(colour, 2), numel(paths));
for k = 1:numel(paths), seq(:, :, k) = rgb2gray(squeeze(colour(:, :, :, k))); end
end
