$ErrorActionPreference = 'SilentlyContinue'
$reportDir = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\report'))
$report = Get-ChildItem -LiteralPath $reportDir -Filter '*.html' | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if (-not $report) { Write-Output 'NO_REPORT'; exit 1 }

Start-Process -FilePath $report.FullName -UseShellExecute $true
Start-Sleep -Milliseconds 1500

Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public class ReportWindow {
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool IsZoomed(IntPtr hWnd);
}
'@

$match = $report.BaseName
$proc = Get-Process | Where-Object { $_.MainWindowTitle -and $_.MainWindowTitle -like "*$match*" } | Select-Object -First 1
if ($proc) {
    [ReportWindow]::ShowWindow($proc.MainWindowHandle, 3) | Out-Null
    [ReportWindow]::SetForegroundWindow($proc.MainWindowHandle) | Out-Null
    Write-Output ('MAXIMIZED=' + [ReportWindow]::IsZoomed($proc.MainWindowHandle))
    Write-Output ('TITLE=' + $proc.MainWindowTitle)
} else {
    Write-Output 'WINDOW_NOT_FOUND'
}
