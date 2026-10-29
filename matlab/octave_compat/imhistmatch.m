function output = imhistmatch(source, target, bins)
% Octave-only approximate CDF mapping; not bit-exact MATLAB histogram matching.
% This directory is added only under Octave and never shadows MATLAB functions.
% Like MATLAB, the output has the class of `source`: MEF-SSIMd calls this with uint8
% and stores the result in a uint8 array, SPD-MEF calls it with double in [0, 1].
if nargin < 3, bins = 64; end
klass = class(source);
source = im2double(source);
target = im2double(target);
output = zeros(size(source));
for channel = 1:size(source,3)
    a = source(:,:,channel); b = target(:,:,min(channel,size(target,3)));
    source_hist = imhist(a,256); target_hist = imhist(b,bins);
    source_cdf = cumsum(source_hist)/numel(a);
    target_cdf = cumsum(target_hist)/numel(b);
    mapping = zeros(256,1);
    for index = 1:256
        match = find(target_cdf >= source_cdf(index),1);
        if isempty(match), match = bins; end
        mapping(index) = (match-1)/(bins-1);
    end
    indices = min(256,max(1,floor(a*255+0.5)+1));
    output(:,:,channel) = reshape(mapping(indices),size(a));
end
if strcmp(klass, 'uint8')
    output = im2uint8(output);
elseif strcmp(klass, 'uint16')
    output = im2uint16(output);
end
end
