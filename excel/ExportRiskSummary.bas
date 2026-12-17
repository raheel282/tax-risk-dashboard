Attribute VB_Name = "modExportSummary"
Option Explicit

' Exports the Case Summary sheet for the company currently selected in cell C4
' (named range CompanyNum) as:
'   exports\RiskSummary_<company>_<date>.pdf
'   exports\RiskSummary_<company>_<date>.xlsx   (values only, no links back to this workbook)
' and appends a row to the ExportLog table.
'
' Import: VBA editor > File > Import File... > ExportRiskSummary.bas, then save as .xlsm.

Public Sub ExportRiskSummary()
    Dim ws As Worksheet
    Dim companyNum As String, companyName As String, band As String
    Dim folder As String, baseName As String
    Dim newWb As Workbook

    Set ws = ThisWorkbook.Worksheets("Case Summary")
    Application.Calculate

    companyNum = Trim$(CStr(ws.Range("CompanyNum").Value))
    companyName = CStr(ws.Range("C7").Value)
    band = CStr(ws.Range("C12").Value)

    If companyNum = "" Or companyName = "" Then
        MsgBox "Choose a valid company number in cell C4 first.", vbExclamation, "Export risk summary"
        Exit Sub
    End If
    If ThisWorkbook.Path = "" Then
        MsgBox "Save this workbook first so the export has a folder to go in.", vbExclamation, "Export risk summary"
        Exit Sub
    End If

    folder = ThisWorkbook.Path & Application.PathSeparator & "exports"
    If Dir(folder, vbDirectory) = "" Then MkDir folder
    baseName = folder & Application.PathSeparator & "RiskSummary_" & companyNum & "_" & Format(Date, "yyyy-mm-dd")

    On Error GoTo Failed
    Application.ScreenUpdating = False

    ' 1. PDF of the printable summary
    ws.ExportAsFixedFormat Type:=xlTypePDF, Filename:=baseName & ".pdf", _
        Quality:=xlQualityStandard, IncludeDocProperties:=True, _
        IgnorePrintAreas:=False, OpenAfterPublish:=False

    ' 2. Values-only workbook copy (formulas would point back at this file)
    ws.Copy
    Set newWb = ActiveWorkbook
    With newWb.Worksheets(1)
        .UsedRange.Value = .UsedRange.Value
        .Cells.Validation.Delete
        .Range("D4").Value = "Exported " & Format(Now, "dd-mmm-yyyy hh:nn")
    End With
    Application.DisplayAlerts = False
    newWb.SaveAs Filename:=baseName & ".xlsx", FileFormat:=xlOpenXMLWorkbook
    Application.DisplayAlerts = True
    newWb.Close SaveChanges:=False

    ' 3. Log it
    LogExport companyNum, companyName, band, baseName & ".pdf"

    Application.ScreenUpdating = True
    MsgBox "Exported risk summary for " & companyName & " (" & companyNum & ")" & vbCrLf & baseName & ".pdf", _
        vbInformation, "Export risk summary"
    Exit Sub

Failed:
    Application.ScreenUpdating = True
    Application.DisplayAlerts = True
    MsgBox "Export failed: " & Err.Description, vbCritical, "Export risk summary"
End Sub

Private Sub LogExport(ByVal companyNum As String, ByVal companyName As String, _
                      ByVal band As String, ByVal filePath As String)
    Dim tbl As ListObject, rw As ListRow
    Set tbl = ThisWorkbook.Worksheets("Export Log").ListObjects("ExportLog")

    ' The template ships with one empty row; reuse it the first time.
    If tbl.ListRows.Count = 1 And IsEmpty(tbl.DataBodyRange.Cells(1, 1).Value) Then
        Set rw = tbl.ListRows(1)
    Else
        Set rw = tbl.ListRows.Add
    End If
    rw.Range.Cells(1, 1).Value = Now
    rw.Range.Cells(1, 1).NumberFormat = "dd-mmm-yyyy hh:mm"
    rw.Range.Cells(1, 2).Value = companyNum
    rw.Range.Cells(1, 3).Value = companyName
    rw.Range.Cells(1, 4).Value = band
    rw.Range.Cells(1, 5).Value = filePath
End Sub
