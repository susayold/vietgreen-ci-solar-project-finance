# VietGreen | GO! Mall debt sizing and sponsor review

## Reviewed edition · 24 Dec 2026

The base debt screen passes while sponsor NPV is negative VND 95.17bn. Check financial viability, debt coverage and price limits separately.

**Try it** · Terms B6 → Approval B6:B11 → Returns B31

[Updated workbook and Power BI](VietGreen-review.zip) · [Desktop checks](delivery/verified-desktop.csv) · [Excel tests](delivery/VietGreen.review.csv)

Check InputAudit before using the results. A failed sync leaves the prior snapshot visible. The original test inputs and desktop.csv remain for comparison.

[Download Excel and Power BI together](VietGreen-review.zip) · [Review PDF](delivery/VietGreen.pdf) · [Excel](delivery/VietGreen.xlsx) · [PBIP](delivery/PowerBI/Finance.pbip)

![Executive review](delivery/VietGreen.png)

## Quyết định thẩm định

Tạm hoãn phê duyệt. Với giá giả định 3.460 đồng/kWh áp dụng cho điện tiêu thụ tại chỗ và không ghi doanh thu cho điện dư, công suất vay theo P90 là 143,17 tỷ đồng. DSCR ràng buộc ở mức 1,35 lần. NPV vốn chủ âm 95,17 tỷ đồng dù kịch bản cơ sở trả được nợ. Yêu cầu dữ liệu tiêu thụ theo khoảng thời gian, điều kiện hạn chế phát, thỏa thuận bán điện dư, báo giá EPC và điều khoản PPA trước khi chốt.

Nếu thu tiền chậm thêm 90 ngày, DSCR thấp nhất còn 0,97 lần. Kịch bản tổng hợp giảm còn 0,52 lần và cần hỗ trợ 10,40 tỷ đồng để bù thiếu và phục hồi quỹ dự phòng. Phương án tái cấp vốn cuối năm thứ năm chỉ có ý nghĩa nếu còn đủ điều kiện tín dụng.

## Distinguish the underwriting cases

[GreenYellow](https://www.greenyellow.com/en/business-case/go-mall-solar-production-gy-vietnam/) reports ten sites, 9 MWp and 13 GWh. [Corrected energy screen](../../public/data/energy.json) estimates 9.31 GWh self-consumed with a synthetic load profile. The remaining 3.69 GWh earns no revenue unless a surplus tariff is entered. P90 of 11.7 GWh is an assumed haircut. These are not measured interval data or lender terms.

This separate underwriting extension preserves the historical [corrected 19-project release](../../public/data/model.json). The earlier all-generation convention, 25 operating years and 20-year contract differ from this conservative 20-year, on-site case. The earlier sponsor floor already exceeds its assumed customer ceiling. Do not blend model outputs.

- Draw construction debt pro rata to a fixed twelve-month curve. Sponsor funds IDC on average balances, the upfront fee and six months of forward service. Assume all construction uses occur at COD for return calculations. No merchant tail, tax shield, loss carryforward or residual proceeds. The cash tax model is illustrative.
- Size debt against leverage, DSCR, LLCR and PLCR. Sculpt on P90 and distribute P50 cash only after service and reserve requirements. Check the modeled reserve, distribution locks and maturity. Stress paths preserve principal and use original reserve targets. Delay reduces first-year production and adds carry. A higher depreciation base can improve tax-adjusted DSCR after an overrun even as equity value falls.
- The refinance comparison discounts an alternative ten-year annuity back to year five at the original loan rate and deducts an illustrative fee. It excludes future prepayment costs and does not change the base loan.

## Local review

Extract the entire ZIP to a short writable path on Windows. Open **VietGreen.xlsx** in Excel Desktop. The first tab shows the decision, Guide explains the assumptions and gold cells are planning inputs. Keep sheet names, keys and row order fixed.

Run **Start-Planning.cmd** once per session with Power BI Desktop and Windows PowerShell available. Keep the minimized watcher running and save the workbook. Wait for SYNC OK in Planning-sync.log and switch pages if a visual remains cached. The script recalculates a temporary copy and updates the local model. Opening the PBIP alone uses the packaged snapshot. Changes are local to the session. No Python or hosted refresh is needed. Keep a clean copy of the package.

## Verification

15 worksheets · 6 report pages · 24 miniature KPI charts · 739 numeric comparisons in Power BI Desktop. [Excel controls and shocks](delivery/VietGreen.test.json) · [DAX checks](delivery/checks.json) · [Desktop results](delivery/desktop.csv) · [Cell map](delivery/mapping.json) · [Source fingerprints](sources.csv).

The Desktop run validates the local engine, workbook synchronization and DAX results. Automated schema and geometry checks cover report definitions. Pixel appearance in Power BI is outside these tests.
