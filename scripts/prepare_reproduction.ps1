$ErrorActionPreference = 'Stop'
$projectRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..'))
if (Test-Path -LiteralPath (Join-Path $projectRoot 'models\final\mf.npz')) {
    throw 'This workspace already has final models. Use a fresh extracted copy for reproduction.'
}
$moves = @(
    @('configs\final_locked.json', 'configs\reference_final_locked.json'),
    @('results\phase5', 'results\reference_phase5')
)
foreach ($pair in $moves) {
    $sourcePath = [IO.Path]::GetFullPath((Join-Path $projectRoot $pair[0]))
    $targetPath = [IO.Path]::GetFullPath((Join-Path $projectRoot $pair[1]))
    if (-not $sourcePath.StartsWith($projectRoot + '\') -or -not $targetPath.StartsWith($projectRoot + '\')) {
        throw 'Path outside project.'
    }
    if (Test-Path -LiteralPath $targetPath) {
        throw "Reference destination already exists: $targetPath"
    }
}
foreach ($pair in $moves) {
    $sourcePath = Join-Path $projectRoot $pair[0]
    $targetPath = Join-Path $projectRoot $pair[1]
    if (Test-Path -LiteralPath $sourcePath) {
        Move-Item -LiteralPath $sourcePath -Destination $targetPath
    }
}
Write-Output 'Packaged final report and lock preserved as reference. Follow QUICKSTART to reproduce a new run.'
