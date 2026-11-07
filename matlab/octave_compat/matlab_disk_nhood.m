function nhood = matlab_disk_nhood(r)
% Neighbourhood of MATLAB's default strel('disk', r) (n = 4), for Octave.
%
% MATLAB approximates a disk of radius r >= 3 by dilating four periodic lines (Adams
% 1993; Jones & Soille 1996) and then two short lines to make up the radius. Octave's
% strel('disk') is a true Euclidean disk, so imopen with it differs. This rebuilds the
% MATLAB footprint from that construction; it reproduces the N=21 shape recorded from
% native MATLAB in Evaluation/m3/NOTES.md (41x41, top row 21 wide) and is checked against
% the Python twin in tests/test_metrics.py. Not yet compared with getnhood() in MATLAB
% for r = 11; matlab/probe_matlab.m exports that.
if r < 3
    [xx, yy] = meshgrid(-r:r);
    nhood = xx.^2 + yy.^2 <= r^2;
    return;
end
v = [1 0; 1 1; 0 1; -1 1];          % [row col] offsets as in strel.m (n = 4)
theta = pi / 8;
k = 2 * r / (cot(theta) + 1 / sin(theta));
nhood = true;
for q = 1:4
    rp = floor(k / norm(v(q, :)));
    nhood = dilate_full(nhood, periodic_line(rp, v(q, :)));
end
[rows, ~] = find(nhood);
rows = rows - floor((size(nhood, 1) + 1) / 2);
len = 2 * ((r - max(rows)) - 1) + 1;
if len >= 3
    nhood = dilate_full(nhood, true(1, len));
    nhood = dilate_full(nhood, true(len, 1));
end
end

function se = periodic_line(p, v)
% 2p+1 points at offsets -p*v .. p*v, as strel('periodicline', p, v).
offsets = (-p:p)' * v;
extent = max(abs(offsets), [], 1);
se = false(2 * extent + 1);
for i = 1:size(offsets, 1)
    se(offsets(i, 1) + extent(1) + 1, offsets(i, 2) + extent(2) + 1) = true;
end
end

function out = dilate_full(a, b)
out = conv2(double(a), double(b), 'full') > 0;
end
