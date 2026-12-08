$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$projectPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $projectPython)) {
    throw 'Missing .venv. Follow docs/QUICKSTART.md to install the environment.'
}
$requiredFiles = @('models/baselines_train/model.npz', 'models/baselines_train/metadata.json', 'data/processed/train.csv', 'data/processed/movies.csv', 'results/phase2/validation_report.json')
if (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'results/phase5/test_report.json')) {
    $requiredFiles = @('configs/final_locked.json', 'models/final/metadata.json', 'models/final/baselines.npz', 'models/final/item_cf.npz', 'models/final/mf.npz', 'data/processed/train_validation.csv', 'data/processed/movies.csv')
}
foreach ($requiredFile in $requiredFiles) {
    if (-not (Test-Path -LiteralPath (Join-Path $PSScriptRoot $requiredFile))) {
        throw 'Missing data or model. Follow docs/QUICKSTART.md for this project version.'
    }
}
& $projectPython -m streamlit run app/app.py --browser.gatherUsageStats=false
exit $LASTEXITCODE
