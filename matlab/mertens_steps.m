function [R, info] = mertens_steps(I, prm)
%MERTENS_STEPS Mertens exposure fusion with explicit parameters and its intermediates.
% Built from the authors' own code (external/exposure-fusion: gaussian_pyramid,
% laplacian_pyramid, reconstruct_laplacian_pyramid). With default parameters the result
% equals the unchanged exposure_fusion(I, [1 1 1]) exactly (checked by mertens_steps_check).
%
%   I    double (H, W, 3, N) in [0, 1], any exposure order.
%   prm  struct, all optional:
%          contrast, saturation, exposure  cue exponents (default 1; 0 switches a cue off,
%                                         exactly as exposure_fusion does)
%          sigma                          well-exposedness spread (default 0.2)
%          levels                         pyramid depth (default: the authors' rule
%                                         floor(log2(min(H, W))))
%   R     raw reconstruction (not clipped; the caller clips, as the study does)
%   info  struct with C, S, E (raw cues), W (normalised weights), pyr (blended Laplacian
%         pyramid of the result) and nlev.
if nargin < 2, prm = struct(); end
a = getp(prm, 'contrast', 1);
b = getp(prm, 'saturation', 1);
g = getp(prm, 'exposure', 1);
sig = getp(prm, 'sigma', 0.2);
nlev = getp(prm, 'levels', []);

r = size(I, 1); c = size(I, 2); N = size(I, 4);
C = zeros(r, c, N); S = C; E = C;
h = [0 1 0; 1 -4 1; 0 1 0];
for i = 1:N
    C(:, :, i) = abs(imfilter(rgb2gray(I(:, :, :, i)), h, 'replicate'));
    Rc = I(:, :, 1, i); Gc = I(:, :, 2, i); Bc = I(:, :, 3, i);
    mu = (Rc + Gc + Bc) / 3;
    S(:, :, i) = sqrt(((Rc - mu).^2 + (Gc - mu).^2 + (Bc - mu).^2) / 3);
    E(:, :, i) = exp(-.5 * (Rc - .5).^2 / sig.^2) .* exp(-.5 * (Gc - .5).^2 / sig.^2) ...
        .* exp(-.5 * (Bc - .5).^2 / sig.^2);
end

W = ones(r, c, N);
if a > 0, W = W .* C.^a; end
if b > 0, W = W .* S.^b; end
if g > 0, W = W .* E.^g; end
W = W + 1e-12;
W = W ./ repmat(sum(W, 3), [1 1 N]);

if isempty(nlev)
    pyr = gaussian_pyramid(zeros(r, c, 3));
else
    pyr = gaussian_pyramid(zeros(r, c, 3), nlev);
end
nlev = length(pyr);
for i = 1:N
    pyrW = gaussian_pyramid(W(:, :, i), nlev);
    pyrI = laplacian_pyramid(I(:, :, :, i), nlev);
    for l = 1:nlev
        w = repmat(pyrW{l}, [1 1 3]);
        pyr{l} = pyr{l} + w .* pyrI{l};
    end
end
R = reconstruct_laplacian_pyramid(pyr);
info = struct('C', C, 'S', S, 'E', E, 'W', W, 'nlev', nlev);
info.pyr = pyr;
end

function v = getp(s, name, default)
if isfield(s, name) && ~isempty(s.(name)), v = s.(name); else, v = default; end
end
