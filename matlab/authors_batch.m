function authors_batch(jobs_csv)
% Run the authors' own code on a list of exposure stacks (CO2 validation, and the
% proposal's fallback if our port misses parity).
%
%   jobs_csv: header "id,method,out,inputs". method is 'mertens' (exposure_fusion with
%             exponents [1 1 1], unchanged), 'spd_robust' (unchanged spd_mef) or
%             'spd_baseline' (the instrumented copy with replacement disabled; see
%             spd_instrumented.m). inputs are '|'-separated image paths, darkest first.
%   Each job writes <out> (.mat, -v7) with the raw double result R, seconds, and the
%   runtime's rgb2gray coefficients. <jobs_csv>.done marks completion.
% Images are read with imread and scaled by 1/255, as the authors' loaders do.
root = fileparts(fileparts(mfilename('fullpath')));
addpath(fullfile(root,'external','exposure-fusion'));
spd_instrumented(root);
coefficients = squeeze(rgb2gray(reshape(eye(3),[1 3 3])))'; %#ok<NASGU>
rows = readcell(jobs_csv,'Delimiter',',','NumHeaderLines',1,'TextType','char');
for i = 1:size(rows,1)
    method = rows{i,2}; out = rows{i,3};
    if exist(out,'file'), continue; end
    paths = strsplit(rows{i,4},'|');
    first = imread(paths{1});
    I = zeros([size(first,1) size(first,2) 3 numel(paths)]);
    for k = 1:numel(paths)
        image = imread(paths{k});
        if ndims(image) == 2, image = repmat(image,[1 1 3]); end
        I(:,:,:,k) = double(image) / 255;
    end
    begin = tic;
    switch method
        case 'mertens'
            R = exposure_fusion(I,[1 1 1]);
        case 'spd_robust'
            R = spd_mef(I);
        case 'spd_baseline'
            R = m3_instrumented(I,'m3Baseline',true);
        otherwise
            error('authors_batch:method','unknown method %s',method);
    end
    seconds = toc(begin); %#ok<NASGU>
    folder = fileparts(out);
    if ~exist(folder,'dir'), mkdir(folder); end
    save(out,'R','seconds','coefficients','-v7');
end
fclose(fopen([jobs_csv '.done'],'w'));
end
