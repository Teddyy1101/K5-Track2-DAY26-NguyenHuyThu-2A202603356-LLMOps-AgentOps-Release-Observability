# Báo cáo cá nhân · Day26 Release gate — NguyenHuyThu-2A202603356

## 1. Thông tin

- Họ tên: Nguyễn Huy Thứ
- MSSV: 2A202603356
- Email: 26ai.thunh@vinuni.edu.vn
- Link repository: https://github.com/Teddyy1101/K5-Track2-DAY26-NguyenHuyThu-2A202603356-LLMOps-AgentOps-Release-Observability
- Dataset version: `ds-f4492ddb66` (20 ticket); dữ liệu cao điểm `ds-f509e9e612`
- Hệ điều hành / Python: Windows 11 / Python 3.12.6, google-adk 2.16.1, langfuse 4.18.0

## 2. CP1 — Trace agent ADK

| Example | Cần thấy | Trace id | Ảnh |
|---|---|---|---|
| 1 | span tool `say_hello` | `4cf5d5ae51c743011e94c11a32dc3f92` | [cp1-trace-example1.png](../../submission/evidence/cp1-trace-example1.png) |
| 2 `hello-agent-request` | tag `google-adk`, `cookbook`; metadata `example=named-trace` | `3c4ae734796767f4093c11ae2a00159c` | [cp1-trace-named.png](../../submission/evidence/cp1-trace-named.png) |
| 3 `research-pipeline` | span `researcher` và `writer`, token từng lần gọi (researcher 20 vào / 97 ra, writer 203 vào / 38 ra) | `4ba894c940dda79a156769a1f741307a` | [cp1-trace-pipeline.png](../../submission/evidence/cp1-trace-pipeline.png) |
| 4 `adk-request` | score `user-feedback` = 1 (NUMERIC) | `d0d5b3762baf0fc0502d70ebc024b49b` | [cp1-trace-score.png](../../submission/evidence/cp1-trace-score.png) |

Ngoài ảnh chụp, cây span, token, version và score của mọi trace dẫn trong báo cáo này được xuất từ API Langfuse vào [langfuse-traces-export.txt](../../submission/evidence/langfuse-traces-export.txt).

Trong trace Example 2, cả 5 span (invocation, agent, 2 lần gọi LLM, tool) đều mang tên `hello-agent-request` và 2 tag. Trace Example 1 không đặt attributes nên chỉ có tên mặc định `invocation [hello_app]`.

**Vì sao Example 2 phải dùng `run_async()`.** `propagate_attributes` lưu tên trace, tag và metadata trong OTel context, tức là trong `contextvars` của Python. Span chỉ nhận được các giá trị đó nếu nó được tạo trong cùng context. `run_async()` chạy agent ngay trong task đang gọi nên luôn cùng context. `run()` thì tạo một thread mới với event loop riêng, và thread mới trong Python bắt đầu với `contextvars` rỗng. Khi đó span của agent không thấy tên và tag, trace sẽ mất tên.

Tôi đã kiểm tra lại điều này trên bản đang cài. Từ source `google/adk/runners.py` của ADK 2.16.1, `run()` gọi `contextvars.copy_context().run` trước khi mở thread, nên nó tự chép context sang. Chạy thử hai cách với LLM giả và bộ xuất span trong bộ nhớ, cả hai đều giữ được `langfuse.trace.name`. Vậy lỗi mất attributes phụ thuộc vào phiên bản ADK. `run_async()` vẫn là lựa chọn đúng vì nó không dựa vào việc chép context này, không chặn event loop đang chạy, và docstring của `run()` cũng ghi là chỉ dùng để thử trên máy.

## 3. CP2 — Release unit và baseline

- **Digest của v1:** `sha256:417e8368e80dc27a`
- **Trong digest:** `model`, `params`, `prompt`, `tools`, vì đổi bất kỳ trường nào trong số này thì câu trả lời, chi phí hoặc độ trễ có thể đổi. **Ngoài digest:** `name`, `description`, `commit_message`, vì chúng chỉ mô tả. Nếu đưa chúng vào, sửa một lỗi chính tả trong mô tả cũng tạo ra "version mới" dù hành vi y hệt. Key được sắp xếp trước khi băm nên đổi thứ tự dòng trong YAML không đổi digest.

**Metric baseline v1** (report `submission/reports/eval-v1-417e8368.json`):

| score | category | priority | escalate | json_valid | tool_error | p95 | cost/item |
|---|---|---|---|---|---|---|---|
| 66,7% | 90% | **50%** | 60% | 100% | 0% | 1074 ms | $0.000065 |

**Field yếu nhất là `priority` (sai 10/20 ticket)**, sau đó là `escalate` (sai 8/20). Prompt v1 chỉ viết "priority là P1, P2 hoặc P3" mà không nói khi nào là P1, nên model phải đoán.

| Ticket | Nội dung | Đáp án | v1 trả lời | Trace id |
|---|---|---|---|---|
| T033 | Điện thoại hỏng do ướt, 4.500.000 đồng, khách VIP | P1, escalate | P3, không escalate | `c56f3cf363101318fb12cac040ac530f` |
| T021 | Tủ lạnh mini vỡ, 11.500.000 đồng | P1, escalate | P3, escalate | `5cbc71217091a0e611fdfe26929ed617` |

Ảnh lọc Langfuse theo version `v1-417e8368`: [cp2-langfuse-filter-v1.png](../../submission/evidence/cp2-langfuse-filter-v1.png).

T021 còn cho thấy hai field mâu thuẫn nhau: mức ưu tiên thấp nhất nhưng vẫn chuyển cấp.

**Khi sửa `v1.yaml` sau khi đăng ký.** Tôi đổi temperature 0.2 thành 0.3 trên một bản sao của repo rồi chạy `eval --label production`. Lệnh dừng với exit code 1:

> File release/bundles/v1.yaml đã bị sửa sau khi đăng ký: digest sha256:f749318531a3be89 khác sha256:417e8368e80dc27a trong registry. Version là bất biến — hoàn tác thay đổi và tạo bundle mới.

Như vậy là đúng. Nếu "v1" có thể đổi nội dung thì report và trace cũ gắn v1 không còn nói về thứ đang chạy, và rollback về v1 không chắc khôi phục được hành vi cũ. Nhãn `production` thì được phép dời, vì nó chỉ trả lời câu "version nào đang chạy".

## 4. CP3 — Eval gate

**Lần INCONCLUSIVE** (log: [cp3-gate-inconclusive.txt](../../submission/evidence/cp3-gate-inconclusive.txt)): so `eval --bundle release/bundles/v1.yaml --limit 10` với baseline đầy đủ. Kết quả INCONCLUSIVE, exit 2, lý do `candidate: n = 10 < min_samples = 15`. Bundle này chính là v1, nên kết quả không nói bản này xấu, chỉ nói 10 ticket là chưa đủ để kết luận.

**Lần thử với `scratch/v1-temp.yaml`** (v1 với temperature 0.9, log: [cp3-gate-scratch.txt](../../submission/evidence/cp3-gate-scratch.txt)): **FAIL**, exit 1.

| Check | Giá trị | Ngưỡng | |
|---|---|---|---|
| json_valid_rate | 1,0000 | ≥ 0,95 | đạt |
| tool_error_rate | 0,0000 | ≤ 0,05 | đạt |
| **score_drop** | **0,0667** | ≤ 0,02 | **hỏng** |
| p95_latency_ratio | 1,0000 | ≤ 1,3 | đạt |
| cost_ratio | 1,0000 | ≤ 2,0 | đạt |

Score giảm từ 66,7% xuống 60,0%, cả ba field cùng giảm (category 85%, priority 45%, escalate 50%). Tôi cũng thử temperature 0.5 và 0.7: score 65,0%, `score_drop` = 0,0167, vẫn PASS. Mức giảm đó chỉ bằng một field sai thêm trên 60 lượt chấm. Với 20 ticket, gate không phân biệt được thay đổi nhỏ như vậy với nhiễu.

**INCONCLUSIVE khác FAIL thế nào.** FAIL là đã đủ số liệu và số liệu cho thấy bản này hỏng, nên phải sửa bundle. INCONCLUSIVE là chưa đủ số liệu, nên phải chạy thêm hoặc chờ judge, chưa chắc phải sửa bundle. Không được coi là PASS, vì khi đó chỉ cần judge bị treo hay bộ test bị cắt ngắn là mọi bản lỗi đều lọt. Lần release `--judge-timeout 0.3` của tôi là ví dụ: candidate đạt score 86,7% nhưng chỉ 15/20 ticket được chấm (coverage 75%, cần 90%), nên gate vẫn tạm dừng. Vì lý do này, hàm `decide` xét thiếu bằng chứng trước khi tính check.

**Vì sao `score_drop` so với baseline.** Ngưỡng tuyệt đối không biết production đang tốt đến đâu. Nếu đặt ngưỡng 60%, bản temperature 0.9 (60,0%) vừa đủ qua dù kém production 6,7 điểm. Sau khi v2 lên production (88,3%), một bản 75% cũng sẽ qua ngưỡng đó dù tụt hơn 13 điểm. So với baseline thì yêu cầu tự tăng theo chất lượng của production.

## 5. CP4 — Candidate và phát hành

**Sửa gì trong `v2.yaml`** (`sha256:3d84e3a2f3b4eb2a`): chỉ sửa prompt, giữ nguyên model, params và tool để biết chắc thay đổi nào tạo ra kết quả.

1. Định nghĩa P1, P3, P2 theo thứ tự xét, nhắm vào `priority` (50%).
2. Gắn `escalate` với P1, nhắm vào `escalate` (60%) và lỗi mâu thuẫn ở T021.

Tôi rút các luật này bằng cách đối chiếu nội dung ticket với nhãn đúng: trễ từ 6 ngày là P1, hàng hỏng của khách VIP là P1, và `escalate` đúng khi và chỉ khi ticket là P1. Có hai giới hạn. Một là luật được viết sau khi đã xem nhãn của bộ dữ liệu dùng để chấm, nên con số trên 20 ticket có thể lạc quan. Hai là dữ liệu không có ticket VIP trễ 3–4 ngày, nên mốc "từ 3 ngày" là giả định cần hỏi lại đội vận hành.

| Metric | v1 | v2 |
|---|---|---|
| score | 66,7% | **88,3%** |
| category / priority / escalate | 90% / 50% / 60% | 90% / **80%** / **95%** |
| p95 latency | 1074 ms | 1122 ms |
| cost / item | $0.000065 | $0.000082 |

`priority` sửa đúng thêm 6 ticket, `escalate` thêm 7 ticket. `category` đứng yên vì tôi không đổi phần đó. v2 còn sai priority ở T007, T019, T041 và T053, dù luật trong prompt đã bao phủ các ticket này.

**Đánh đổi:** p95 tăng 4,5% (tỉ lệ 1,0447, giới hạn 1,3) và cost tăng 26% (tỉ lệ 1,2615, giới hạn 2,0), đều do prompt dài hơn. Đổi lại score tăng 21,7 điểm, và cả hai tỉ lệ còn cách xa giới hạn.

**Các lần release:**

| Action | Release id | Evidence |
|---|---|---|
| `paused` (coverage 75% < 90%) | `rel-c4e3e7119f` | [baseline](../../submission/reports/rel-c4e3e7119f-baseline.json), [candidate](../../submission/reports/rel-c4e3e7119f-candidate.json), [gate](../../submission/reports/rel-c4e3e7119f-gate.json) |
| `promoted` (5/5 check đạt) | `rel-feaa8dea15` | [baseline](../../submission/reports/rel-feaa8dea15-baseline.json), [candidate](../../submission/reports/rel-feaa8dea15-candidate.json), [gate](../../submission/reports/rel-feaa8dea15-gate.json) |

- Log đầy đủ: [cp4-release.txt](../../submission/evidence/cp4-release.txt)
- Link PR có check `eval-gate` xanh: [PR #1](https://github.com/Teddyy1101/K5-Track2-DAY26-NguyenHuyThu-2A202603356-LLMOps-AgentOps-Release-Observability/pull/1), [lần chạy CI](https://github.com/Teddyy1101/K5-Track2-DAY26-NguyenHuyThu-2A202603356-LLMOps-AgentOps-Release-Observability/actions/runs/48985945275), ảnh [cp4-pr-green.png](../../submission/evidence/cp4-pr-green.png). Check chạy lúc 21:31, sau lần promote lúc 17:58, vì Actions trên fork ban đầu bị tắt (mục 8). Kết quả gate trên CI và trên máy giống nhau
- So trace trên cùng ticket **T033**: v1 `9c9338b5836b03c20d0134b2c87c66a7` trả về P3, không escalate. v2 `55c9468de98301dadd6d19a37a66bdf4` trả về P1, escalate, đúng đáp án. Ảnh: [v1](../../submission/evidence/cp4-trace-v1.png), [v2](../../submission/evidence/cp4-trace-v2.png)

## 6. CP5 — Báo cáo sự cố hotfix

**Tóm tắt.** Hotfix đổi model từ `logix-mini` sang `logix-pro`. Chất lượng tăng, nhưng cost mỗi ticket gấp 16,8 lần và p95 gấp 1,75 lần. Gate chặn, bản này lên production bằng override, sau đó được rollback về v2.

**Timeline** (giờ GMT+7):

| Giờ | Sự kiện | Release id |
|---|---|---|
| 17:58:40 | Nhận hotfix "Nâng model để tăng chất lượng phân loại"; lệnh `ci` trên máy ra FAIL | — |
| 17:58:47 | Gate FAIL, `blocked`, production vẫn là v2 | `rel-de880f70f0` |
| 17:58:53 | Sales ép lên, `override-promoted`, production = v3 | `rel-443798d136` |
| 17:58:54 | `eval --label production` xác nhận cost và latency tăng | — |
| 17:59:01 | `rolled-back`, production = v2 | `rel-cbe10323d0` |
| 21:34:52 | PR #2 chạy `eval-gate` trên GitHub Actions: check đỏ, không merge | — |

v3 giữ nhãn production trong 8 giây, vì đây là diễn tập và các lệnh chạy liền nhau. PR của hotfix được mở sau chuỗi lệnh này, do Actions trên fork bị tắt. Trong quy trình thật, PR đỏ phải có trước khi ai đó chạy `release`. Log đầy đủ: [cp5-incident.txt](../../submission/evidence/cp5-incident.txt).

**Thay đổi trong hotfix** (`diff` với v2): chỉ một trường, `model: logix-mini` → `logix-pro`. Digest đổi từ `3d84e3a2f3b4eb2a` thành `27ec50617c814150`. Commit message chỉ nói về chất lượng, không nhắc tới chi phí hay độ trễ.

**Nguyên nhân gốc và bằng chứng**

| Bước | Bằng chứng |
|---|---|
| Trường bị đổi | `model` (diff ở trên) |
| Trace T033 | v2: 904 ms, $0.000084 (`aa57f2db9eb17fc2683f23e9551d3d4a`). Hotfix: 1749 ms, $0.001395 (`55e4eb839fbf0c52bf43a765ed69f707`, ảnh [cp5-trace-hotfix-1.png](../../submission/evidence/cp5-trace-hotfix-1.png)). Hai bản trả lời giống nhau, đều đúng |
| Trace T016 | v2: 1122 ms, $0.000082 (`2bf3c0de9ed2e22971cb5d0d20b14ba1`). Hotfix: 1970 ms, $0.001375 (`ef9aea9255b389e2d018399ff5fca27a`, ảnh [cp5-trace-hotfix-2.png](../../submission/evidence/cp5-trace-hotfix-2.png)). Hai bản trả lời giống nhau, đều đúng |
| Check hỏng | `p95_latency_ratio` = 1,7527 > 1,3 (1122 → 1966 ms); `cost_ratio` = 16,7927 > 2,0 ($0.000082 → $0.001377) |
| Check vẫn đạt | `json_valid` 100%; `tool_error` 0%; `score_drop` = −0,0667, tức score **tăng** từ 88,3% lên 95,0% |

Hai trace trên cho thấy vấn đề rõ nhất: cùng câu trả lời nhưng trả gấp khoảng 17 lần tiền và chờ lâu hơn khoảng 0,85 giây. Độ trễ ở đây là giá trị mô phỏng, nằm trong metadata `latency_ms_simulated` của trace. Các trace này lọc được theo version `cand-27ec5061`. Sau override, trace của bản đang chạy mang version `v3-27ec5061`, ví dụ T033 `27853dec87b38d03c588d658da707009`.

**Tác động.** Nếu giữ v3, mỗi 1 triệu ticket tốn khoảng 1377 USD thay vì 82 USD (giá giả lập của lab). Đổi lại đúng thêm 4 trên 60 field được chấm.

**Nếu policy chỉ có ngưỡng tuyệt đối thì có bắt được không? Không.** Policy `gate-v1` có hai ngưỡng tuyệt đối, và hotfix qua cả hai: `json_valid_rate` 100% (≥ 95%) và `tool_error_rate` 0% (≤ 5%). Thêm một ngưỡng score tuyệt đối cũng không giúp gì vì score của hotfix cao hơn production. Chỉ hai check so với baseline bắt được lỗi này.

**Override:** tên `emergency-promotion-v1`, reason "Sales yêu cầu phát hành trong tối nay; chấp nhận cost và p95 vượt policy tạm thời, rollback ngay sau khi quan sát", ticket INC-2601. Override nên được kiểm soát như sau:

- Người duyệt khác người yêu cầu. Hiện CLI chỉ kiểm reason và ticket không rỗng, nên một người vẫn tự làm được hết.
- Có thời hạn: quá hạn mà chưa có bản PASS thì tự rollback.
- Gắn với một digest cụ thể, và tự mở việc theo dõi sau sự cố.
- Đếm số lần override mỗi tháng. Override nhiều nghĩa là ngưỡng hoặc quy trình đang sai.

**Rollback:** `python src/run.py rollback --to-version 2 --reason "v3 làm cost/item gấp 16,8 lần và p95 gấp 1,75 lần so với v2" --ticket INC-2601`, mất 2,6 giây kể cả việc dời nhãn trên Langfuse. Chỉ cần số version đích, lý do và ticket. Nhanh hơn rollback code vì v2 đã có sẵn trong registry và đã qua gate, nên chỉ phải dời nhãn `production`; rollback code phải revert, review, build rồi deploy lại.

**Phòng ngừa:**

1. Thêm ngưỡng tuyệt đối cho cost mỗi ticket và p95. So với baseline có điểm yếu: nhiều lần tăng 1,9 lần liên tiếp vẫn qua từng lần một.
2. PR đổi `model` phải ghi ước tính chi phí và có người phụ trách ngân sách duyệt.
3. Bắt buộc check `eval-gate` xanh trong branch protection, vì check đỏ mà không bắt buộc thì vẫn merge được. Ảnh PR #2 cho thấy đúng điều này: check đỏ nhưng nút Merge vẫn bấm được.
4. Nếu cần chất lượng của `logix-pro`, chỉ chuyển các ticket khó sang model này và chạy canary trước.

- Link PR có check `eval-gate` đỏ: [PR #2](https://github.com/Teddyy1101/K5-Track2-DAY26-NguyenHuyThu-2A202603356-LLMOps-AgentOps-Release-Observability/pull/2), [lần chạy CI](https://github.com/Teddyy1101/K5-Track2-DAY26-NguyenHuyThu-2A202603356-LLMOps-AgentOps-Release-Observability/actions/runs/48986238989), ảnh [cp5-pr-red.png](../../submission/evidence/cp5-pr-red.png). Bước test công khai đạt, chỉ bước eval gate hỏng, nên check đỏ là do gate chặn. PR không được merge

## 7. Bonus

### B1 — Canary

`tests/test_my_canary.py` có 4 test:

1. Mở 200 session ở 5% rồi tăng lên 25% và 50%: không session nào đổi bundle. Test cũng kiểm rằng có session *sẽ* bị lật nếu bốc thăm lại, để chắc là test có ý nghĩa.
2. Session mới theo đúng tỉ lệ hiện tại.
3. Sau `abort`: trả về đúng danh sách cần drain, session đang mở giữ nguyên bundle, session mới về stable kể cả khi ai đó tăng lại tỉ lệ.
4. Session đã đóng không nằm trong danh sách drain.

Tôi đã sửa `assign` thành bốc thăm lại mỗi lượt để thử: test 1 và 3 fail như mong đợi.

**Vì sao hash ổn định theo session_id vẫn chưa đủ.** Hash chỉ cố định *bucket*, còn cohort là kết quả so bucket với tỉ lệ *hiện tại*. Một ticket ở bucket 12 là stable khi tỉ lệ 5%, nhưng ở lượt sau, khi tỉ lệ lên 25%, nó thành canary dù hash không đổi. Vì vậy phải lưu cohort ở lượt đầu. Khi chạy nhiều máy chủ, phần lưu này phải nằm ở kho dùng chung, không phải trong bộ nhớ như bản lab.

### B2 — Drift

PSI = **1,0573 → `drift`** (log: [b2-drift.txt](../../submission/evidence/b2-drift.txt)). `giao_tre` tăng từ 25% lên 57,5%, `hang_hong` giảm từ 40% xuống 5%.

| v2 (cùng bundle) | score | category | priority | escalate | json_valid |
|---|---|---|---|---|---|
| Dữ liệu thường | 88,3% | 90% | 80% | 95% | 100% |
| Cao điểm (`submission/reports/eval-v2-peak.json`) | 86,7% | 85% | 90% | 85% | **90%** |

**Metric có đổi dù bundle không đổi.** Score tổng chỉ giảm 1,6 điểm, nhưng từng phần đổi nhiều hơn: escalate giảm 10 điểm, priority tăng 10 điểm. `json_valid` xuống 90%, dưới ngưỡng 95% của policy, do 2 ticket trả JSON hỏng, thiếu dấu nháy ở `priority`: P012 `fee1ea028c338aa9901580925b56c1c7` và P015 `d1c5ac7a8879e8b3e70bbe7e804bedbf`. Với 20 ticket thì mỗi ticket là 5 điểm. Trên đủ 40 ticket cao điểm, `json_valid` là 95% và score vẫn 86,7%. Vì vậy tôi chưa kết luận drift làm hỏng JSON, chỉ coi đó là tín hiệu cần theo dõi.

**Ngưỡng cảnh báo đề xuất.** Tôi đo xem PSI tự dao động bao nhiêu khi *không* có drift, bằng cách rút lặp 2.000 lần từ bộ ticket thường (`scratch/psi_noise.py`):

| Số ticket trong cửa sổ | PSI p95 khi không drift | Báo động giả ở ngưỡng 0,2 |
|---|---|---|
| 20 | 1,041 | 48,2% |
| 50 | 0,220 | 6,3% |
| 100 | 0,097 | 0,1% |
| 200 | 0,050 | 0,0% |

Với cửa sổ 20 ticket, ngưỡng 0,2 gần như vô dụng: PSI 1,0573 của tôi chỉ nhỉnh hơn mức p95 của nhiễu. Drift ở đây vẫn có thật, vì so 60 ticket thường với 40 ticket cao điểm cho PSI 0,4365. Tôi đề xuất:

- Chỉ tính PSI khi cửa sổ có ít nhất 100 ticket, so với phân phối tham chiếu lấy từ nhiều dữ liệu hơn.
- PSI > 0,1 thì ghi nhận. PSI > 0,2 trong hai cửa sổ liên tiếp thì báo người trực và chạy lại eval trên dữ liệu mới.
- Chỉ báo khẩn khi metric cũng xấu đi. Riêng PSI cao chưa phải lý do rollback, vì bundle không đổi.
- Dùng phân phối tham chiếu riêng cho mùa cao điểm đã biết trước.

## 8. Khó khăn và cách xử lý

| Vấn đề | Nguyên nhân | Cách xử lý |
|---|---|---|
| `py -3.11` báo `Unable to create process` | Launcher trỏ tới bản Python 3.11 không còn trên máy | Dùng Python 3.12.6 (đề yêu cầu 3.10 trở lên) |
| Report `--limit 10` có thể ghi đè report baseline | Tên file mặc định chỉ gồm tên bundle và digest, nên hai lần eval v1 trùng tên | Đặt `--out` riêng cho lần `--limit 10` và lần `--dataset peak` |
| Kết quả `run()` khác điều đề bài mô tả | ADK 2.16.1 tự chép context sang thread mới | Đọc source, viết thử nghiệm so hai cách (mục 2) |
| PR không chạy check nào, chạy tay báo `Workflow dispatch failed` | GitHub tắt workflow trên repo fork cho tới khi chủ repo bật | Bật Actions trong tab Actions, rồi đẩy commit rỗng để PR chạy lại check |
| Gọi API trace của Langfuse để lấy trace id báo lỗi, API score trả về 410 | Langfuse Cloud đã bỏ các endpoint cũ từ 16/11/2026 | Dùng `/api/public/v2/observations` và `/api/public/v3/scores` |

## 9. Tự đánh giá

**Điểm tự chấm theo `RUBRIC.md`.** Điểm dưới đây tính khi đã có đủ ảnh và hai PR. Phần test ẩn tôi không tự kiểm được, chỉ dựa vào 9 test công khai và 50 test tự viết đều pass.

| Tiêu chí | Tự chấm | Căn cứ |
|---|---:|---|
| C1 | 10/10 | Đủ 4 trace đúng yêu cầu; giải thích `run_async` có kiểm chứng trên bản ADK đang cài |
| C2 | 15/15 | Digest đúng đặc tả; baseline có trace và version; có 2 trace minh họa field yếu nhất |
| C3 | 25/25 | Đủ 3 kết quả và 5 check; có lần INCONCLUSIVE và lần FAIL tự tạo |
| C4 | 19/20 | v2 PASS, audit có `paused` rồi `promoted`. Trừ 1 vì luật trong v2 viết sau khi xem nhãn của bộ dữ liệu chấm |
| C5 | 19/20 | Đủ chuỗi chặn, override, rollback và bằng chứng. Trừ 1 vì PR hotfix mở sau khi đã chạy release, chưa đúng thứ tự trong CP5 |
| C6 | 10/10 | Đủ file theo `SUBMISSION.md` |
| **Tổng** | **98/100** | |
| Bonus | 10/10 | B1 có 4 test, đã thử làm hỏng code để chắc test bắt được lỗi; B2 có đo nhiễu của PSI |

**Điều học được nhiều nhất.** "Tốt hơn" chưa đủ để phát hành. Hotfix của tôi có score 95,0%, cao hơn production 88,3%, và commit message cũng nói đúng là chất lượng tăng. Nếu chỉ nhìn chất lượng thì tôi đã duyệt. Hai check so với baseline mới cho thấy cái giá: cost gấp 16,8 lần và p95 gấp 1,75 lần. Phần B2 cho tôi bài học tương tự về số liệu: PSI 1,0573 trông rất lớn, nhưng với cửa sổ 20 ticket thì chỉ riêng nhiễu cũng có thể tạo ra mức 1,041.

## 10. Tài liệu tham khảo

- Tài liệu: slide Day26; tài liệu trong repo đề bài; Langfuse Cookbook "Observability for Google ADK"; source `google-adk` 2.16.1 (`runners.py`).
- Công cụ AI: Claude Code, dùng để viết code các TODO, test, thiết kế `v2.yaml`.
