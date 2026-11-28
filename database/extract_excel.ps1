param(
    [string]$InputDirectory = (Join-Path (Split-Path $PSScriptRoot -Parent) 'Insumos'),
    [string]$OutputDirectory = (Join-Path $PSScriptRoot 'staging')
)

$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Force -Path $OutputDirectory | Out-Null
$excel = New-Object -ComObject Excel.Application
$excel.Visible = $false
$excel.DisplayAlerts = $false
try {
    Get-ChildItem -LiteralPath $InputDirectory -Filter '*.xlsx' | ForEach-Object {
        $workbook = $excel.Workbooks.Open($_.FullName, 0, $true)
        try {
            $sheet = $workbook.Worksheets.Item(1)
            $range = $sheet.UsedRange
            $values = $range.Value2
            $rowCount = $range.Rows.Count
            $columnCount = $range.Columns.Count
            $headers = @()
            for ($column = 1; $column -le $columnCount; $column++) {
                $value = $values[1, $column]
                $headers += if ($null -eq $value) { '' } else { [string]$value }
            }
            $records = [System.Collections.Generic.List[object]]::new()
            for ($row = 2; $row -le $rowCount; $row++) {
                $record = @()
                $hasValue = $false
                for ($column = 1; $column -le $columnCount; $column++) {
                    $value = $values[$row, $column]
                    if ($null -ne $value -and [string]$value -ne '') { $hasValue = $true }
                    $record += ,$value
                }
                if ($hasValue) { $records.Add($record) }
            }
            @{ headers = $headers; rows = @($records.ToArray()) } |
                ConvertTo-Json -Depth 8 |
                Set-Content -Encoding utf8 (Join-Path $OutputDirectory ($_.BaseName + '.json'))
        }
        finally {
            $workbook.Close($false)
        }
    }
}
finally {
    $excel.Quit()
    [System.Runtime.Interopservices.Marshal]::ReleaseComObject($excel) | Out-Null
}
Write-Output "Extracción completada: $OutputDirectory"
