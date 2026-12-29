# Put a private copy of R for Windows, with the packages the app uses, into a folder that is then shipped inside
# the "Full" installer:   pwsh packaging/windows/prepare_r.ps1 -Version 4.5.2 -Dest build\R
#
# R is installed silently with the official CRAN installer into -Dest (nothing is registered on the machine),
# the packages are installed as binaries into its own library, and everything the app cannot use (documentation,
# help pages, tests, translations, Tcl/Tk, headers and static libraries) is removed. Licence files are kept.
param(
  [Parameter(Mandatory = $true)][string]$Version,
  [Parameter(Mandatory = $true)][string]$Dest
)
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
Set-PSDebug -Trace 1

$Dest = [System.IO.Path]::GetFullPath($Dest)
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$installer = Join-Path $env:TEMP "R-$Version-win.exe"
$urls = @(
  "https://cran.r-project.org/bin/windows/base/old/$Version/R-$Version-win.exe",
  "https://cran.r-project.org/bin/windows/base/R-$Version-win.exe",
  "https://cloud.r-project.org/bin/windows/base/old/$Version/R-$Version-win.exe"
)
$got = $false
foreach ($url in $urls) {
  try {
    Write-Host "Downloading $url"
    Invoke-WebRequest -Uri $url -OutFile $installer -UseBasicParsing
    if ((Get-Item $installer).Length -gt 50MB) { $got = $true; break }
  } catch { Write-Host "  not there: $($_.Exception.Message)" }
}
if (-not $got) { throw "The R $Version installer could not be downloaded." }
Write-Host ("Installer: {0:N1} MB" -f ((Get-Item $installer).Length / 1MB))

if (Test-Path $Dest) { Remove-Item -Recurse -Force $Dest }
$log = Join-Path $env:TEMP "R-install.log"
$p = Start-Process -FilePath $installer -Wait -PassThru -ArgumentList @(
  "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/NOICONS", "/CURRENTUSER",
  "/MERGETASKS=!desktopicon,!quicklaunchicon,!recordversion,!associate",
  "/DIR=`"$Dest`"", "/LOG=`"$log`"")
Write-Host "R installer exit code: $($p.ExitCode)"
$rscript = Join-Path $Dest "bin\Rscript.exe"
if (-not (Test-Path $rscript)) {
  if (Test-Path $log) { Get-Content $log -Tail 40 }
  throw "R was not installed into $Dest"
}
& $rscript --version

# ---- packages (binaries) into R's own library
& $rscript --vanilla (Join-Path $here "install_r_bundle.R") (Join-Path $Dest "library")
if ($LASTEXITCODE -ne 0) { throw "Installing the R packages failed." }

function Size($path) { "{0:N0} MB" -f ((Get-ChildItem -Recurse -File $path | Measure-Object Length -Sum).Sum / 1MB) }
Write-Host "Before trimming: $(Size $Dest)"

# ---- trim (licence files stay: COPYING, share\licenses, every package's DESCRIPTION / LICENSE)
$uninstall = Get-ChildItem $Dest -Filter "unins*" -File
$uninstall | Remove-Item -Force
foreach ($d in @("doc\manual", "doc\html", "tests", "Tcl", "include", "share\texmf", "share\make", "share\java", "library\translations", "library\tcltk")) {
  $full = Join-Path $Dest $d
  if (Test-Path $full) { Remove-Item -Recurse -Force $full }
}
Get-ChildItem (Join-Path $Dest "library") -Directory | ForEach-Object {
  foreach ($d in @("doc", "help", "html", "tests", "demo", "po", "include", "unitTests", "examples", "java", "shiny", "www", "htmlwidgets")) {
    $full = Join-Path $_.FullName $d
    if (Test-Path $full) { Remove-Item -Recurse -Force $full }
  }
  # static libraries and import libraries are only needed to compile packages
  Get-ChildItem $_.FullName -Recurse -File -Include *.a, *.lib, *.o, *.h, *.hpp -ErrorAction SilentlyContinue | Remove-Item -Force
}
if (Test-Path (Join-Path $Dest "library\BUNDLED-VERSIONS.txt")) { Move-Item -Force (Join-Path $Dest "library\BUNDLED-VERSIONS.txt") (Join-Path $Dest "BUNDLED-VERSIONS.txt") }
if (-not (Test-Path (Join-Path $Dest "COPYING"))) {
  $copying = Join-Path $Dest "doc\COPYING"
  if (Test-Path $copying) { Copy-Item $copying (Join-Path $Dest "COPYING") } else { throw "R's COPYING file is missing." }
}
Write-Host "After trimming: $(Size $Dest)"

# ---- it must still work, with only its own library
$env:R_LIBS = Join-Path $Dest "library"; $env:R_LIBS_USER = "NULL"; $env:R_LIBS_SITE = "NULL"
& $rscript --vanilla -e "library(ggplot2); library(lme4); library(emmeans); library(svglite); library(ragg); cat('R bundle ok:', R.version.string, '\n'); print(.libPaths())"
if ($LASTEXITCODE -ne 0) { throw "The trimmed R does not load its packages." }
Get-Content (Join-Path $Dest "BUNDLED-VERSIONS.txt") | Select-Object -First 60
Set-PSDebug -Off
