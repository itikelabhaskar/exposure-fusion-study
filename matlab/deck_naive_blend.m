function deck_naive_blend(out)
%DECK_NAIVE_BLEND Figure for the talk: blending with Mertens weights directly vs in a pyramid.
% Uses the authors' 'house' sequence. Writes naive.png, pyramid.png, inputs and weights.
root = fileparts(fileparts(mfilename('fullpath')));
addpath(fullfile(root, 'external', 'exposure-fusion')); addpath(fullfile(root, 'matlab'));
I = load_images(fullfile(root, 'external', 'exposure-fusion', 'house'));
luma = squeeze(mean(mean(mean(I, 1), 2), 3)); [~, order] = sort(luma); I = I(:, :, :, order);
[R, info] = mertens_steps(I, struct());
naive = zeros(size(I, 1), size(I, 2), 3);
for k = 1:size(I, 4), naive = naive + repmat(info.W(:, :, k), [1 1 3]) .* I(:, :, :, k); end
if ~exist(out, 'dir'), mkdir(out); end
imwrite(min(max(naive, 0), 1), fullfile(out, 'naive.png'));
imwrite(min(max(R, 0), 1), fullfile(out, 'pyramid.png'));
for k = 1:size(I, 4)
    imwrite(I(:, :, :, k), fullfile(out, sprintf('input_%d.png', k)));
    imwrite(info.W(:, :, k), fullfile(out, sprintf('weight_%d.png', k)));
    imwrite(min(info.C(:, :, k) / prctile(info.C(:), 99.5), 1).^0.5, fullfile(out, sprintf('contrast_%d.png', k)));  % display gamma 0.5
    imwrite(min(info.S(:, :, k) / 0.5, 1).^0.5, fullfile(out, sprintf('saturation_%d.png', k)));  % display gamma 0.5
    imwrite(info.E(:, :, k), fullfile(out, sprintf('exposedness_%d.png', k)));
end
fprintf('wrote %s\n', out);
end
