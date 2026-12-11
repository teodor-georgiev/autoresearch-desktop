# Build-only prerequisite: uv. No global installation or environment change.
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$stage=Join-Path $PWD 'runtime-stage'
if(Test-Path $stage){throw 'runtime-stage already exists; use a clean build directory'}
New-Item -ItemType Directory -Path $stage | Out-Null
uv python install 3.12.10 --install-dir $stage --no-bin
if($LASTEXITCODE -ne 0){throw 'uv Python installation failed'}
$source=Get-ChildItem $stage -Directory | Where-Object {Test-Path (Join-Path $_.FullName 'python.exe')} | Select-Object -First 1
if(!$source){throw 'Portable Python runtime missing'}
$runtime=Join-Path $PWD 'bundled-runtime'
if(Test-Path $runtime){throw 'bundled-runtime already exists'}
Move-Item $source.FullName $runtime
$py=Join-Path $runtime 'python.exe'
uv pip install --python $py --target (Join-Path $runtime 'Lib\site-packages') --link-mode copy --no-deps --only-binary :all: --requirement runtime-requirements.txt
if($LASTEXITCODE -ne 0){throw 'Runtime wheel installation failed'}
$env:PYTHONNOUSERSITE='1'
& $py -I -c "import sys,sqlite3,ssl,matplotlib,PIL,psutil,numpy; print(sys.executable); print(sys.version); print(matplotlib.__version__,PIL.__version__,psutil.__version__,numpy.__version__)"
if($LASTEXITCODE -ne 0){throw 'Runtime import smoke failed'}
