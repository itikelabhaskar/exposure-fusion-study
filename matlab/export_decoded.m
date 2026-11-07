function export_decoded(jobs_csv)
% Decode images with MATLAB's imread and write them losslessly as 8-bit PNG.
%
%   jobs_csv: header "src,dst,height,width". height/width 0 keeps the decoded size;
%             otherwise the image is resized with imresize(..., [height width]) using
%             its default (bicubic with antialiasing), the path DeghostingIQA used for
%             its reduced fused images and the one validated in M4.
% Writes <jobs_csv>.done when every row is written. Used so that a study's fusion and
% its official metric read exactly the same pixels (PROTOCOL.md D6).
rows = readcell(jobs_csv, 'Delimiter', ',', 'NumHeaderLines', 1, 'TextType', 'char');
for i = 1:size(rows, 1)
    image = imread(rows{i, 1});
    if ndims(image) == 2
        image = repmat(image, [1 1 3]);
    end
    target = [rows{i, 3} rows{i, 4}];
    if all(target > 0) && ~isequal([size(image, 1) size(image, 2)], target)
        image = imresize(image, target);
    end
    folder = fileparts(rows{i, 2});
    if ~exist(folder, 'dir')
        mkdir(folder);
    end
    imwrite(image, rows{i, 2});
end
fclose(fopen([jobs_csv '.done'], 'w'));
end
