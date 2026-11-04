param(
    [string]$Workspace = 'C:\Users\EMRE\Desktop\tez'
)
$ErrorActionPreference = 'Stop'
$proposalDocx = Join-Path $Workspace 'output\tubitak2209a_2026\01_Arastirma_Onerisi.docx'
$proposalPdf = Join-Path $Workspace 'output\tubitak2209a_2026\02_Arastirma_Onerisi.pdf'
$wordInstance = $null
$proposalDocument = $null
try {
    $wordInstance = New-Object -ComObject Word.Application
    $wordInstance.Visible = $false
    $wordInstance.DisplayAlerts = 0
    $wordInstance.AutomationSecurity = 3
    $proposalDocument = $wordInstance.Documents.Open($proposalDocx, $false, $true, $false)
    $proposalDocument.Repaginate()
    $proposalDocument.ExportAsFixedFormat($proposalPdf, 17)
    Write-Output "PDF exported from the proposal document."
}
finally {
    if ($null -ne $proposalDocument) {
        $proposalDocument.Close(0)
        [void][System.Runtime.InteropServices.Marshal]::FinalReleaseComObject($proposalDocument)
    }
    if ($null -ne $wordInstance) {
        $wordInstance.Quit(0)
        [void][System.Runtime.InteropServices.Marshal]::FinalReleaseComObject($wordInstance)
    }
}
