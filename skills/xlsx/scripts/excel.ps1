# Excel COM worker, run by excel.py (arguments arrive in environment variables, never in the command line).
# It opens a temporary copy made by excel.py, never the user's file.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$action = $env:XL_ACTION
$us = [Globalization.CultureInfo]::GetCultureInfo('en-US')
$xl = $null; $wb = $null; $code = 0; $job = [IntPtr]::Zero

Add-Type -TypeDefinition @'
using System; using System.Text; using System.Globalization; using System.Runtime.InteropServices;
public static class XlGuard {
  [StructLayout(LayoutKind.Sequential)] struct Basic { public long a, b; public uint flags; public UIntPtr c, d; public uint e; public UIntPtr f; public uint g, h; }
  [StructLayout(LayoutKind.Sequential)] struct Extended { public Basic basic; public long i1, i2, i3, i4, i5, i6; public UIntPtr j, k, l, m; }
  [DllImport("user32.dll")] public static extern int GetWindowThreadProcessId(IntPtr h, out int id);
  [DllImport("kernel32.dll")] static extern IntPtr CreateJobObject(IntPtr a, string n);
  [DllImport("kernel32.dll")] static extern bool SetInformationJobObject(IntPtr j, int c, ref Extended i, int l);
  [DllImport("kernel32.dll")] static extern IntPtr OpenProcess(uint a, bool b, int id);
  [DllImport("kernel32.dll")] static extern bool AssignProcessToJobObject(IntPtr j, IntPtr p);
  static string Plain(string s) { return s.Replace("\\", "\\\\").Replace("\t", "\\t").Replace("\n", "\\n").Replace("\r", "\\r"); }
  // one line per used cell: sheet, row, column, kind of value, value, formula. Cell by cell in PowerShell is far too slow
  public static void Grid(StringBuilder to, string sheet, object[,] f, object[,] v, int row, int column) {
    string name = Plain(sheet); to.Append(name).Append("\t0\t0\t-\t\t\n");
    for (int i = v.GetLowerBound(0); i <= v.GetUpperBound(0); i++)
      for (int j = v.GetLowerBound(1); j <= v.GetUpperBound(1); j++) {
        object value = v[i, j]; string formula = f[i, j] as string;
        if (formula == null || !formula.StartsWith("=")) formula = "";
        if (value == null && formula == "") continue;
        string kind = value is double ? "n" : value is bool ? "b" : value is int ? "e" : "s";
        string text = value is double ? ((double)value).ToString("R", CultureInfo.InvariantCulture) : Convert.ToString(value, CultureInfo.InvariantCulture);
        to.Append(name).Append('\t').Append(row + i - v.GetLowerBound(0)).Append('\t').Append(column + j - v.GetLowerBound(1))
          .Append('\t').Append(kind).Append('\t').Append(Plain(text ?? "")).Append('\t').Append(Plain(formula)).Append('\n');
      }
  }
  public static void Limit(IntPtr job, uint flags) { var i = new Extended(); i.basic.flags = flags; SetInformationJobObject(job, 9, ref i, Marshal.SizeOf(i)); }
  // a job that ends the process when this PowerShell ends, however it ends
  public static IntPtr Tie(int id) { var job = CreateJobObject(IntPtr.Zero, null); Limit(job, 0x2000); AssignProcessToJobObject(job, OpenProcess(0x0101, false, id)); return job; }
}
'@

# PowerShell caches the type of the first COM assignment, and reads formats and formulas in the user's locale:
# going through InvokeMember with en-US solves both
function Set-Com($target, $name, $v) {
    if ($v -is [psobject]) { $v = $v.psobject.BaseObject }
    [void]$target.GetType().InvokeMember($name, 'SetProperty', $null, $target, @($v), $us)
}

function Get-Com($target, $name) { , $target.GetType().InvokeMember($name, 'GetProperty', $null, $target, $null, $us) }  # arrays stay 2D

function Get-Letters([int]$n) { $t = ''; while ($n) { $n--; $t = [string][char](65 + $n % 26) + $t; $n = [Math]::Floor($n / 26) }; $t }

# formulas and values of a sheet in one call each: cell by cell is far too slow on large sheets
function Get-Grid($ws) {
    $u = $ws.UsedRange
    $f = Get-Com $u $script:fx; $v = $u.Value2
    if ($f -isnot [array]) {
        $f2 = [Array]::CreateInstance([object], 1, 1); $f2[0, 0] = $f; $f = $f2
        $v2 = [Array]::CreateInstance([object], 1, 1); $v2[0, 0] = $v; $v = $v2
    }
    @{ row = $u.Row; column = $u.Column; f = $f; v = $v }
}

function Test-Narrow($ws, $g, [int]$i, [int]$j) {
    $row = $g.row + $i - $g.v.GetLowerBound(0); $column = $g.column + $j - $g.v.GetLowerBound(1)
    if (([string]$ws.Cells.Item($row, $column).Text) -match '^#+$') {
        $script:found += "$($ws.Name)!$(Get-Letters $column)$row = ####"
    }
}

function Find-Narrow($ws, $g, [int]$j, [int]$from, [int]$to) {
    $low = -1; $high = -1; $numbers = @()
    for ($i = $from; $i -le $to; $i++) {
        $v = $g.v[$i, $j]
        if ($v -isnot [double]) { continue }
        $numbers += $i
        if ($low -lt 0 -or $v -lt $g.v[$low, $j]) { $low = $i }
        if ($high -lt 0 -or $v -gt $g.v[$high, $j]) { $high = $i }
    }
    if (-not $numbers.Count) { return }
    if ($script:looked -gt 20000) {
        if ($script:unchecked -notcontains $ws.Name) { $script:unchecked += $ws.Name }
        return
    }
    $script:looked++
    $column = $g.column + $j - $g.v.GetLowerBound(1); $base = $g.row - $g.v.GetLowerBound(0)
    $block = $ws.Range($ws.Cells.Item($base + $numbers[0], $column), $ws.Cells.Item($base + $numbers[-1], $column))
    # a mixed property reads as DBNull
    $looks = @($block.NumberFormat, $block.Font.Size, $block.Font.Bold, $block.Font.Name, $block.MergeCells, $block.ShrinkToFit)
    if ($numbers.Count -le 3) { foreach ($i in $numbers) { Test-Narrow $ws $g $i $j } }
    elseif (@($looks | Where-Object { $null -eq $_ -or $_ -is [DBNull] }).Count -or $block.MergeCells) {
        $middle = $numbers[[int]($numbers.Count / 2)]
        Find-Narrow $ws $g $j $numbers[0] ($middle - 1)
        Find-Narrow $ws $g $j $middle $numbers[-1]
    }
    else { foreach ($i in @($low, $high | Select-Object -Unique)) { Test-Narrow $ws $g $i $j } }
}

function Get-Charts {
    foreach ($ws in $wb.Worksheets) {
        $i = 0
        foreach ($co in $ws.ChartObjects()) { $i++; @{ key = "$($ws.Name)|$i"; chart = $co.Chart; label = "$($ws.Name)!$($co.Name)" } }
    }
    foreach ($c in $wb.Charts) { @{ key = "sheet|$($c.Name)"; chart = $c; label = $c.Name } }
}

# #### and axis problems: what only the text shown or the chart tells
function Get-Shown {
    $script:found = @(); $script:looked = 0; $script:unchecked = @()
    foreach ($ws in $wb.Worksheets) {
        $g = Get-Grid $ws
        for ($j = $g.v.GetLowerBound(1); $j -le $g.v.GetUpperBound(1); $j++) {
            Find-Narrow $ws $g $j $g.v.GetLowerBound(0) $g.v.GetUpperBound(0)
        }
    }
    foreach ($item in @(Get-Charts)) {
        try {   # doughnuts have no value axis
            $axis = $item.chart.Axes(2)
            if ($axis.MinimumScaleIsAuto) { continue }
            foreach ($s in $item.chart.SeriesCollection()) {
                if (@($s.Values | Where-Object { $_ -lt $axis.MinimumScale }).Count) {
                    $script:found += "$($item.label): values below the axis minimum $($axis.MinimumScale)"; break
                }
            }
        } catch {}
    }
}

function Write-Grid($path) {
    $text = New-Object Text.StringBuilder
    foreach ($ws in $wb.Worksheets) {
        $g = Get-Grid $ws
        [XlGuard]::Grid($text, $ws.Name, $g.f, $g.v, $g.row, $g.column)
    }
    [IO.File]::WriteAllText($path, $text.ToString())
}

function Get-Snapshot {
    $series = @{}; $names = @{}; $print = @{}; $tables = @{}; $cfs = @(); $unread = @()
    foreach ($ws in $wb.Worksheets) {
        $n = $ws.Name
        if ($ws.PageSetup.PrintArea) { $print[$n] = [string]$ws.PageSetup.PrintArea }
        foreach ($t in $ws.ListObjects) { $tables["$n|$($t.Name)"] = $t.Range.Address($false, $false) }
        foreach ($cf in $ws.Cells.FormatConditions) {
            $one = ''; try { $one = [string](Get-Com $cf 'Formula1') } catch {}
            $cfs += , @($n, $cf.AppliesTo.Address($false, $false), $one)
        }
    }
    foreach ($name in $wb.Names) {
        if ($name.Name -match '(^|!)(_xl|Print_|_FilterDatabase)') { continue }
        $names[$name.Name] = [string](Get-Com $name 'RefersTo')
    }
    foreach ($item in @(Get-Charts)) {
        try {
            $i = 0
            foreach ($s in $item.chart.SeriesCollection()) { $i++; $series["$($item.key)|$i"] = [string](Get-Com $s 'Formula') }
        } catch { $unread += $item.label }   # waterfall, treemap...: their series cannot be read
    }
    Get-Shown
    @{ series = $series; names = $names; print = $print; tables = $tables; cf = $cfs; unread = $unread
       shown = @($script:found); unchecked = [bool]$script:unchecked.Count; date1904 = [bool]$wb.Date1904 }
}

$codes = @{ -2146826281 = '#DIV/0!'; -2146826246 = '#N/A'; -2146826259 = '#NAME?'; -2146826288 = '#NULL!'
            -2146826252 = '#NUM!'; -2146826265 = '#REF!'; -2146826273 = '#VALUE!'; -2146826243 = '#SPILL!' }
function Show-Value($v) {
    if ($v -is [int]) { if ($codes.ContainsKey($v)) { return $codes[$v] } else { return 'error' } }
    if ($null -eq $v) { return 'empty' }
    if ($v -is [double]) { return $v.ToString('G10', [Globalization.CultureInfo]::InvariantCulture) }
    [string]$v
}

function Get-Result($ws, $expression) { $ws.GetType().InvokeMember('Evaluate', 'InvokeMethod', $null, $ws, @($expression), $script:us) }

function Write-Json($path, $data) {
    [IO.File]::WriteAllText("$path.tmp", (ConvertTo-Json -InputObject $data -Depth 8 -Compress))
    Move-Item -LiteralPath "$path.tmp" -Destination $path
}

try {
    $xl = New-Object -ComObject Excel.Application
    $own = 0; [void][XlGuard]::GetWindowThreadProcessId([IntPtr]$xl.Hwnd, [ref]$own)
    $job = [XlGuard]::Tie($own)
    Set-Content -LiteralPath $env:XL_PIDFILE -Value $own
    # session-only settings: nothing here is remembered in the user's Excel
    $xl.Visible = $false
    $xl.DisplayAlerts = $false
    $xl.AutomationSecurity = 3   # macros disabled
    # no link update, read only; the dummy passwords turn a password prompt (which would hang) into an error
    try { $wb = $xl.Workbooks.Open($env:XL_IN, 0, $true, 5, 'zero1-no-password') }
    catch { throw 'Excel cannot open this file: it is damaged, protected, or has a part Excel does not accept' }

    # Formula2 keeps dynamic formulas as they are; Excel before 2021 only has Formula
    $script:fx = 'Formula2'
    try { [void](Get-Com $wb.Worksheets.Item(1).Range('A1') 'Formula2') } catch { $script:fx = 'Formula' }

    if ($action -like 'append-*') {
        $ws = $wb.Worksheets.Item($env:XL_SHEET)
        $at = [int]$env:XL_INDEX
        if ($ws.ProtectContents) { throw "the sheet $env:XL_SHEET is protected: unprotect it in Excel first" }
        $byRow = $action -eq 'append-row'
        $kind = $env:XL_KIND
        $used = $ws.UsedRange
        $span = if ($byRow) { $used.Column + $used.Columns.Count - 1 } else { $used.Row + $used.Rows.Count - 1 }
        function Get-Cell($line, $i) { if ($byRow) { ,$ws.Cells.Item($line, $i) } else { ,$ws.Cells.Item($i, $line) } }
        function Get-Line($line, $last) { ,$ws.Range((Get-Cell $line 1), (Get-Cell $line $last)) }
        function Add-Line($line) { if ($byRow) { [void]$ws.Rows.Item($line).Insert() } else { [void]$ws.Columns.Item($line).Insert() } }

        $new = @{}
        if ($env:XL_VALUES) {
            (ConvertFrom-Json $env:XL_VALUES).PSObject.Properties | ForEach-Object {
                $key = if ($byRow) { $ws.Range($_.Name + '1').Column } else { [int]$_.Name }
                $new[[int]$key] = $_.Value
            }
        }
        $last = (@($span) + @($new.Keys) | Measure-Object -Maximum).Maximum
        $target = $at + 1
        $xl.CalculateFull()
        $before = Get-Snapshot
        $before.sheet = $ws.Name
        Write-Grid "$env:XL_SNAP.before-cells"
        Write-Json "$env:XL_SNAP.before" $before
        $wait = [Diagnostics.Stopwatch]::StartNew()
        while (-not (Test-Path -LiteralPath $env:XL_PLAN)) {
            if ($wait.Elapsed.TotalSeconds -gt [int]$env:XL_WAIT) { throw 'no plan received' }
            Start-Sleep -Milliseconds 100
        }
        $plan = [IO.File]::ReadAllText($env:XL_PLAN) | ConvertFrom-Json
        if ($plan.refuse) { throw $plan.refuse }

        $low = [int]$plan.low; $high = [int]$plan.high
        foreach ($shape in $ws.Shapes) {
            if ($shape.Type -eq 4) { continue }   # comment boxes
            $from = if ($byRow) { $shape.TopLeftCell.Row } else { $shape.TopLeftCell.Column }
            $to = if ($byRow) { $shape.BottomRightCell.Row } else { $shape.BottomRightCell.Column }
            if ($from -eq $at -and $to -eq $at) { throw "a picture or shape sits inside the last line: it would be duplicated" }
        }
        foreach ($i in $low..$high) {
            $c = Get-Cell $at $i
            if ($c.MergeCells) {
                $deep = if ($byRow) { $c.MergeArea.Rows.Count } else { $c.MergeArea.Columns.Count }
                if ($deep -gt 1) { throw "merged cells cross the last line ($($c.MergeArea.Address($false, $false)))" }
            }
            if ($c.HasArray) { throw "the last line has an array formula ($($c.Address($false, $false)))" }
        }
        $cells = @(@($low..$high) + @($new.Keys) | Sort-Object -Unique)

        # charts that printed whole before must still do so after a column is widened or a line added
        $printed = @()
        if ($ws.PageSetup.PrintArea) {
            $area = $ws.Range($ws.PageSetup.PrintArea)
            foreach ($co in $ws.ChartObjects()) {
                if ($co.BottomRightCell.Column -le $area.Column + $area.Columns.Count - 1 -and
                    $co.BottomRightCell.Row -le $area.Row + $area.Rows.Count - 1) { $printed += $co.Name }
            }
        }
        # the line goes AFTER the last one, so Excel keeps every existing reference by itself; the native copy
        # carries formulas (absolute ones stay put), formats, validation and conditional formats
        if ($plan.insert) { Add-Line $target }
        function Get-Block($line) { ,$ws.Range((Get-Cell $line $low), (Get-Cell $line $high)) }
        [void](Get-Block $at).Copy((Get-Block $target))
        if ($kind -ne 'continue') {
            [void](Get-Block $target).FormatConditions.Delete()
            [void](Get-Block $target).Validation.Delete()
        }
        $row = Get-Block $target
        [void]$row.ClearComments()
        [void]$row.ClearHyperlinks()
        foreach ($i in $cells) {
            $c = Get-Cell $target $i
            if ($c.MergeCells) {
                $first = if ($byRow) { $c.MergeArea.Column } else { $c.MergeArea.Row }
                if ($first -ne $i) {
                    if ($new.ContainsKey($i)) { throw "value for $($c.Address($false, $false)), which is inside merged cells: give it to the first one" }
                    continue
                }
                $c = Get-Cell $target $i
            }
            if ($new.ContainsKey($i) -or $kind -ne 'continue' -or -not $c.HasFormula) {
                if ($c.MergeCells) { [void]$c.MergeArea.ClearContents() } else { [void]$c.ClearContents() }
            }
            if ($new.ContainsKey($i)) {
                $v = $new[$i]
                if ($v -is [string] -and $v.StartsWith('=')) { Set-Com $c $script:fx $v }
                elseif ($v -is [string] -and $v -match '^\d{4}-\d{2}-\d{2}$') {
                    $day = [datetime]::ParseExact($v, 'yyyy-MM-dd', [Globalization.CultureInfo]::InvariantCulture)
                    $serial = $day.ToOADate()
                    if ($wb.Date1904) { $serial -= 1462 }
                    Set-Com $c 'Value2' $serial
                    if ((Get-Com $c 'NumberFormat') -eq 'General') { Set-Com $c 'NumberFormat' 'dd/mm/yyyy' }
                }
                elseif ($v -is [string]) {   # text stays text: no guessing of numbers or dates
                    if ((Get-Com $c 'NumberFormat') -ne '@') { $v = "'" + $v }
                    Set-Com $c 'Value2' $v
                }
                elseif ($null -ne $v) { Set-Com $c 'Value2' $v }
            }
            $isText = $new.ContainsKey($i) -and $new[$i] -is [string] -and -not $new[$i].StartsWith('=')
            if ($env:XL_FORMAT -and -not $isText) { Set-Com $c 'NumberFormat' $env:XL_FORMAT }
        }
        if (-not $byRow) { $ws.Columns.Item($target).ColumnWidth = $ws.Columns.Item($at).ColumnWidth }

        # only the ranges that ended exactly on the old last line grow
        foreach ($t in $plan.tables.PSObject.Properties) {
            $sheetName, $tableName = $t.Name -split '\|', 2
            $table = $wb.Worksheets.Item($sheetName).ListObjects.Item($tableName)
            if ($table.Range.Address($false, $false) -ne $t.Value) { [void]$table.Resize($wb.Worksheets.Item($sheetName).Range($t.Value)) }
        }
        foreach ($f in @($plan.formulas)) {
            $c = $wb.Worksheets.Item($f.sheet).Range($f.address)
            if ($c.HasArray -or $c.HasSpill -eq $true -or [string](Get-Com $c 'Formula') -ne [string](Get-Com $c $script:fx)) {
                throw "$($f.sheet)!$($f.address) is an array or dynamic formula that should grow: not handled"
            }
            Set-Com $c $script:fx $f.formula
        }
        foreach ($p in $plan.names.PSObject.Properties) { Set-Com $wb.Names.Item($p.Name) 'RefersTo' $p.Value }
        if (@($plan.series.PSObject.Properties).Count) {
            foreach ($item in @(Get-Charts)) {
                $i = 0
                foreach ($s in $item.chart.SeriesCollection()) {
                    $i++
                    $p = $plan.series.PSObject.Properties["$($item.key)|$i"]
                    if ($p) { Set-Com $s 'Formula' $p.Value }
                }
            }
        }
        foreach ($p in $plan.print.PSObject.Properties) { $wb.Worksheets.Item($p.Name).PageSetup.PrintArea = $p.Value }
        if ($printed.Count) {
            $area = $ws.Range($ws.PageSetup.PrintArea)
            $rows = $area.Rows.Count; $cols = $area.Columns.Count
            foreach ($name in $printed) {
                $corner = $ws.ChartObjects($name).BottomRightCell
                $rows = [Math]::Max($rows, $corner.Row - $area.Row + 1)
                $cols = [Math]::Max($cols, $corner.Column - $area.Column + 1)
            }
            if ($rows -ne $area.Rows.Count -or $cols -ne $area.Columns.Count) {
                $ws.PageSetup.PrintArea = $area.Resize($rows, $cols).Address()
            }
        }
        $xl.CalculateFull()
        if (-not $plan.save) {
            # what each choice would give, one reader at a time, for the list the caller decides on
            $seen = @()
            foreach ($p in @($plan.probes)) {
                $sh = $wb.Worksheets.Item($p.sheet)
                $r = @{ id = $p.id }
                if ($p.kind -eq 'cell' -or $p.kind -eq 'new') {
                    $c = $sh.Range($p.address)
                    $held = [string](Get-Com $c $script:fx)
                    foreach ($how in 'extend', 'keep') {
                        if ($null -eq $p.$how) { continue }
                        try { Set-Com $c $script:fx $p.$how; $xl.Calculate(); $r["${how}_value"] = Show-Value $c.Value2 }
                        catch { $r["${how}_value"] = 'cannot be written here' }
                    }
                    try { Set-Com $c $script:fx $held; $xl.Calculate() } catch {}
                } elseif ($p.kind -eq 'name' -or $p.kind -eq 'series') {
                    foreach ($how in 'extend', 'keep', 'now') {
                        if (-not $p.$how) { continue }
                        try {
                            $sum = Show-Value (Get-Result $sh "SUM($($p.$how))"); $n = Show-Value (Get-Result $sh "COUNTA($($p.$how))")
                            $r[$(if ($how -eq 'now') { 'now' } else { "${how}_value" })] = "sum $sum over $n filled cells"
                        } catch {}
                    }
                }
                $seen += , $r
            }
            Write-Json "$env:XL_SNAP.after" @{ probes = $seen }
        } else {
            $after = Get-Snapshot
            Write-Grid "$env:XL_SNAP.after-cells"
            $format = if ($env:XL_OUT -like '*.xlsm') { 52 } else { 51 }
            $wb.SaveAs($env:XL_OUT, $format)
            Write-Json "$env:XL_SNAP.after" $after
        }
    }
    else {
    $xl.CalculateFull()
    # an error is recognised by its value (an integer code): the text shown is translated with Excel's language
    $errors = @()
    foreach ($ws in $wb.Worksheets) {
        $g = Get-Grid $ws
        $r0 = $g.v.GetLowerBound(0); $c0 = $g.v.GetLowerBound(1)
        for ($i = $r0; $i -le $g.v.GetUpperBound(0); $i++) {
            for ($j = $c0; $j -le $g.v.GetUpperBound(1); $j++) {
                $v = $g.v[$i, $j]
                if ($v -is [int]) {
                    $name = if ($codes.ContainsKey($v)) { $codes[$v] } else { 'error' }
                    $errors += "$($ws.Name)!$(Get-Letters ($g.column + $j - $c0))$($g.row + $i - $r0) = $name"
                }
            }
        }
    }
    Get-Shown
    $errors += @($script:found)
    $errors | ForEach-Object { "ERROR $_" }
    if ($script:unchecked.Count) { "NOT CHECKED for ####: part of $($script:unchecked -join ', ') (too many different looks)"; $code = 1 }
    "calculated by Excel, errors: $($errors.Count)"
    if ($errors.Count) { $code = 1 }

    if ($action -eq 'pdf') { $wb.ExportAsFixedFormat(0, $env:XL_OUT); "pdf: $env:XL_OUT" }
    elseif ($action -eq 'recalc') {
        $format = if ($env:XL_OUT -like '*.xlsm') { 52 } else { 51 }
        $wb.SaveAs($env:XL_OUT, $format)
        "saved: $env:XL_OUT"
    }
    }
}
catch {
    $why = $_.Exception.Message
    if ($why -match 'password') { $why = 'the file needs a password: save it without protection first' }
    [Console]::Error.WriteLine("Excel: $why (line $($_.InvocationInfo.ScriptLineNumber))")
    $code = 2
}
finally {
    if ($wb) { try { $wb.Close($false) } catch {} }
    if ($xl) {
        try {
            if ($xl.Workbooks.Count -gt 0) {
                # the user opened something in our instance: it is theirs now
                if ($job -ne [IntPtr]::Zero) { [XlGuard]::Limit($job, 0) }
                $xl.DisplayAlerts = $true; $xl.AutomationSecurity = 1; $xl.Visible = $true
            } else { $xl.Quit() }
        } catch {}
        [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($xl)
    }
    [GC]::Collect()
}
exit $code
