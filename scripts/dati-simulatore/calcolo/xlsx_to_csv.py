"""Convert the ISTAT bulk xlsx sheets we need to CSV (values only, years >= 2019)."""
import openpyxl, sys, csv
src, sheet_idx, dst, ncols = sys.argv[1], int(sys.argv[2]), sys.argv[3], int(sys.argv[4])
wb = openpyxl.load_workbook(src, read_only=True, data_only=True)
ws = wb.worksheets[sheet_idx]
w = csv.writer(open(dst, 'w', newline='', encoding='utf-8'))
n = 0
for row in ws.iter_rows(values_only=True):
    if isinstance(row[0], int) and row[0] >= 2019:
        w.writerow(row[:ncols]); n += 1
print(dst, n)
