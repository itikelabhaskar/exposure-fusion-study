function mertens_steps_check()
%MERTENS_STEPS_CHECK mertens_steps at defaults must equal the authors' exposure_fusion.
% Uses the authors' own 'house' sequence; prints the largest absolute difference.
root = fileparts(fileparts(mfilename('fullpath')));
reference = fullfile(root, 'external', 'exposure-fusion');
addpath(reference); addpath(fullfile(root, 'matlab'));
I = load_images(fullfile(reference, 'house'));
expected = exposure_fusion(I, [1 1 1]);
actual = mertens_steps(I, struct());
difference = max(abs(expected(:) - actual(:)));
fprintf('mertens_steps vs exposure_fusion: max |diff| = %g\n', difference);
assert(difference == 0, 'mertens_steps differs from the authors'' code');
partial = exposure_fusion(I, [0 1 2]);
actual = mertens_steps(I, struct('contrast', 0, 'saturation', 1, 'exposure', 2));
fprintf('exponents [0 1 2]: max |diff| = %g\n', max(abs(partial(:) - actual(:))));
assert(isequal(partial, actual), 'exponent handling differs');
end
