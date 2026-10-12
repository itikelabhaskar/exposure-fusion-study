function m2_reference()
%M2_REFERENCE Export the unchanged author implementation in MATLAB or Octave.
% From the repository root: addpath('matlab'); m2_reference
% Requires the MATLAB Image Processing Toolbox or Octave image package.
% Exact double arrays: reference.mat plus little-endian .bin per map/image.
% PNGs are lossless display previews, quantised to 16 bits and clipped to [0,1].

root = fileparts(fileparts(mfilename('fullpath')));
reference = fullfile(root, 'external', 'exposure-fusion');
runtime_version = version;
if exist('OCTAVE_VERSION', 'builtin')
    pkg('load', 'image');
    runtime_name = 'Octave';
    runtime_release = runtime_version;
    package_info = pkg('list', 'image');
    image_package_version = package_info{1}.version;
else
    runtime_name = 'MATLAB';
    runtime_release = version('-release');
    image_info = ver('images');
    image_package_version = 'not installed';
    if ~isempty(image_info), image_package_version = image_info(1).Version; end
    availability = struct('runtime', runtime_name, 'version', runtime_version, ...
        'release', runtime_release, 'image_package_version', image_package_version, ...
        'functions', struct('imfilter', exist('imfilter', 'file'), ...
                            'padarray', exist('padarray', 'file'), ...
                            'rgb2gray', exist('rgb2gray', 'file')), ...
        'author_reference', 'not run');
    availability_folder = fullfile(root, 'results', 'm2');
    if ~exist(availability_folder, 'dir'), mkdir(availability_folder); end
    write_json(fullfile(availability_folder, 'matlab_availability.json'), availability);
    assert(~isempty(image_info), 'Image Processing Toolbox is required');
end
output = fullfile(root, 'results', 'm2', ['reference_' lower(runtime_name)]);
[status, pin] = system(sprintf('git -C "%s" rev-parse HEAD', reference));
assert(status == 0 && strcmp(strtrim(pin), ...
    '03e24695607550dce146ed58e2354a12c843eb99'), 'Reference pin mismatch');
addpath(reference);
if ~exist(output, 'dir'), mkdir(output); end

I = load_images(fullfile(reference, 'house'));
files = dir(fullfile(reference, 'house', '*.jpg'));
N = size(I, 4);
brightness = mean(reshape(I, [], N), 1);
[~, order] = sort(brightness);
I = I(:, :, :, order);
file_names = {files(order).name};
C = zeros(size(I, 1), size(I, 2), N);
S = C; E = C;
coefficients = rgb2gray(reshape(eye(3), [1 3 3]));
for k = 1:N
    image = I(:, :, :, k);
    C(:, :, k) = abs(imfilter(rgb2gray(image), ...
        [0 1 0; 1 -4 1; 0 1 0], 'replicate'));
    mu = sum(image, 3) / 3;
    S(:, :, k) = sqrt(sum((image - repmat(mu, [1 1 3])).^2, 3) / 3);
    E(:, :, k) = prod(exp(-0.5 * (image - 0.5).^2 / 0.2^2), 3);
end
W = C .* S .* E + 1e-12;
W = W ./ repmat(sum(W, 3), [1 1 N]);
R = exposure_fusion(I, [1 1 1]);  % Original entry point, never modified.
% Cross-check exported intermediates using the original pyramid helpers.
pyramid = gaussian_pyramid(zeros(size(I, 1), size(I, 2), 3));
for k = 1:N
    wp = gaussian_pyramid(W(:, :, k));
    ip = laplacian_pyramid(I(:, :, :, k));
    for level = 1:length(pyramid)
        pyramid{level} = pyramid{level} + repmat(wp{level}, [1 1 3]) .* ip{level};
    end
end
R_from_exports = reconstruct_laplacian_pyramid(pyramid);
export_check_max_abs = max(abs(R(:) - R_from_exports(:)));
assert(export_check_max_abs < 1e-12, 'Exported cues do not reproduce original output');
weight_sum = sum(W, 3);
assert(max(abs(weight_sum(:) - 1)) < 1e-12);
save(fullfile(output, 'reference.mat'), 'I', 'C', 'S', 'E', 'W', 'R', ...
    'R_from_exports', 'export_check_max_abs', 'coefficients', 'file_names', ...
    'runtime_name', 'runtime_version', 'runtime_release', ...
    'image_package_version', 'pin', '-v7');
for k = 1:N
    write_array(output, sprintf('contrast_%02d', k), C(:, :, k));
    write_array(output, sprintf('saturation_%02d', k), S(:, :, k));
    write_array(output, sprintf('exposedness_%02d', k), E(:, :, k));
    write_array(output, sprintf('weights_%02d', k), W(:, :, k));
    % uint8 exactly recovers the author runtime's decoded JPEG bytes.
    imwrite(uint8(round(I(:, :, :, k) * 255)), ...
        fullfile(output, sprintf('input_%02d.png', k)));
end
write_array(output, 'fused', R);
fid = fopen(fullfile(output, 'runtime.txt'), 'w');
assert(fid >= 0);
fprintf(fid, '%s %s\n', runtime_name, runtime_version);
fprintf(fid, 'runtime_release=%s\n', runtime_release);
fprintf(fid, 'image_package_version=%s\n', image_package_version);
fprintf(fid, 'reference_commit=%s\n', strtrim(pin));
fprintf(fid, 'height=%d width=%d exposures=%d\n', size(I, 1), size(I, 2), N);
fprintf(fid, 'gray_coefficients=%.17g %.17g %.17g\n', coefficients);
fprintf(fid, 'export_check_max_abs=%.17g\n', export_check_max_abs);
fprintf(fid, 'bin_layout=column-major float64 little-endian; shapes in reference.mat\n');
fprintf(fid, 'png=clipped 16-bit preview; use MAT/BIN for comparisons\n');
for k = 1:N, fprintf(fid, 'input_%02d=%s\n', k, file_names{k}); end
fclose(fid);
if strcmp(runtime_name, 'MATLAB')
    availability.author_reference = 'executed';
    availability.export_check_max_abs = export_check_max_abs;
    availability.reference_commit = strtrim(pin);
    write_json(fullfile(root, 'results', 'm2', 'matlab_availability.json'), availability);
end
fprintf('reference_export=PASS\n');
end

function write_array(output, name, array)
assert(all(isfinite(array(:))));
fid = fopen(fullfile(output, [name '.bin']), 'w', 'ieee-le');
assert(fid >= 0);
count = fwrite(fid, array, 'double');
fclose(fid);
assert(count == numel(array));
imwrite(uint16(round(min(max(array, 0), 1) * 65535)), ...
    fullfile(output, [name '.png']));
end

function write_json(path, value)
fid = fopen(path, 'w');
assert(fid >= 0);
fprintf(fid, '%s', jsonencode(value));
fclose(fid);
end
