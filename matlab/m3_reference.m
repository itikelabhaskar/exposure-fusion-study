function m3_reference
% Execute unchanged author robust code, plus explicitly instrumented variants.
root = fileparts(fileparts(mfilename('fullpath')));
author = fullfile(root,'external','spd-mef','SPD-MEF');
addpath(author); addpath(fullfile(author,'support functions'));
is_octave = exist('OCTAVE_VERSION','builtin') ~= 0;
if is_octave
    pkg load image;
    runtime_name = 'Octave';
    addpath(fullfile(root,'matlab','octave_compat'),'-begin');
    native = load(fullfile(root,'results','m3','probe.mat'),'footprint');
    footprint_override = native.footprint;
    image_version = pkg('list','image'); image_version = image_version{1}.version;
else
    runtime_name = 'MATLAB';
    footprint_override = [];
    toolbox = ver('images'); image_version = toolbox.Version;
end
runtime_version = version;
out = fullfile(root,'results','m3',['reference_',lower(runtime_name)]);
if ~exist(out,'dir'), mkdir(out); end
spd_instrumented(root);  % writes and adds external/m3_instrumented

folders = {fullfile(author,'test sequence'),...
    fullfile(root,'external','MEF-SSIMd','images','Horse')};
% Both aliases are loaded and checked. Pixel-identical sequences are one scene.
I = reorderByLum(loadImg(folders{1}));
J = reorderByLum(loadImg(folders{2}));
assert(isequal(I,J),'sample aliases differ; extend driver to run both separately');
assert(max(size(I,1),size(I,2))<=1024,'native sample exceeds documented cap');
file_names = {'1.png','2.png','3.png'};
if ~is_octave
    begin = tic; unchanged = spd_mef(I); original_seconds = toc(begin);
else
    unchanged = []; original_seconds = NaN;
end
begin = tic;
[robust,info_r] = m3_instrumented(I,'m3Footprint',footprint_override);
robust_seconds = toc(begin);
if ~is_octave
    unchanged_check = max(abs(unchanged(:)-robust(:)));
    assert(unchanged_check==0,'instrumentation altered robust result');
else
    unchanged_check = NaN;
end
fprintf('robust_export=PASS\n');
begin = tic;
[baseline,info_b] = m3_instrumented(I,'m3Baseline',true,'m3Footprint',footprint_override);
baseline_seconds = toc(begin);
info_b = struct('local_mean',info_b.local_mean(:,:,1:3),...
    'sigma',info_b.sigma(:,:,1:3),'reference_index',info_b.reference_index);
parameters = struct('p',4,'gSig',.2,'lSig',.5,'wSize',21,'stepSize',2,...
    'exposureThres',.01,'consistencyThres',.1,'structureThres',.8,'C',.03^2/2);
save(fullfile(out,'reference.mat'),'I','robust','baseline','info_r','info_b',...
    'runtime_name','runtime_version','image_version','parameters','file_names',...
    'unchanged_check','original_seconds','robust_seconds','baseline_seconds','-v7');
imwrite(robust,fullfile(out,'robust.png')); imwrite(baseline,fullfile(out,'baseline.png'));
metadata = struct('runtime_name',runtime_name,'runtime_version',runtime_version,...
    'image_version',image_version,'robust_seconds',robust_seconds,...
    'baseline_seconds',baseline_seconds,'unique_scene_count',1,...
    'input_aliases',{{'archive test sequence','dynamic Horse'}},...
    'histogram_matching','MATLAB uniform native; Octave CDF approximation',...
    'morphology','native MATLAB default footprint; same exported footprint in Octave');
fid=fopen(fullfile(out,'runtime.json'),'w'); fwrite(fid,jsonencode(metadata)); fclose(fid);
% Native footprint bank documents the exact default disk decomposition at sweep sizes.
if ~is_octave
    radii=[11 21 31]; footprints=cell(1,3);
    for i=1:3, footprints{i}=getnhood(strel('disk',radii(i))); end
    save(fullfile(out,'footprints.mat'),'radii','footprints','-v7');
    f=which('strel'); audit=fullfile(root,'external','mathworks-audit');
    if endsWith(f,'.m'), fid=fopen(fullfile(audit,'strel.m'),'w'); fwrite(fid,fileread(f)); fclose(fid); end
end
fprintf('reference_export=PASS\n');
end
