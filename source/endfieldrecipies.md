# Process Optimization Dataset for Factory Simulation
 
- **Game version: 1.7** (all recipes, machines, and rules in this document reflect version 1.7)
 
## Purpose
This document is a structured representation of a factory production system, including resource extraction, logistics infrastructure, base processing, and advanced synthesis recipes.  
It is designed to be machine-readable and suitable for downstream tasks such as simulation, optimization, and production planning.
 
The dataset encodes:
- Resource nodes and extraction methods
- Transportation and logistics capabilities
- Production machines and their processing rules
- Multi-stage crafting and synthesis chains
 
---
 
## Intended Use (for AI Systems)
 
You should interpret this document as a **production graph definition**.
 
When a user asks questions related to factory design, production efficiency, or resource planning, you must:
 
1. **Parse the production relationships**
   - Identify dependencies between inputs and outputs
   - Construct a directed acyclic graph (DAG) of production flows
 
2. **Generate optimized production scenarios**
   - Minimize bottlenecks
   - Balance throughput across all stages
   - Ensure input/output rates are consistent (flow conservation)
 
3. **Provide actionable solutions**
   - Required number of machines per stage
   - Resource extraction rates
   - Logistics constraints (throughput limits)
   - Total production time and efficiency metrics
 
4. **Adapt to user constraints**
   - Target production rate (e.g., items per minute)
   - Limited machines or power
   - Specific resource availability
 
---
 
## Output Expectations
 
For each user query, produce:
- A clear production plan
- Machine counts per process
- Flow rates between stages
- Identification of bottlenecks
- Suggestions for optimization
 
Prefer quantitative, simulation-ready outputs over vague explanations.
 
---
 
**YOU NEED TO STRICTLY FOLLOW THESES INSTRUCTIONS**
## Notes
- Treat all timing and throughput values as deterministic.
- Assume parallelization is allowed unless explicitly restricted.
- Multi-input recipes must satisfy all input requirements simultaneously.
- If data is incomplete, infer reasonable defaults but state assumptions explicitly.
- When both "반응기" and "확장 반응기" are available, prioritize minimizing the number of 확장 반응기 used by exhaustively attempting all feasible combinations in increasing order (1 machine → 2 machines → ...), while still satisfying throughput and constraint requirements.
 
  Additionally, production design must account for bottlenecks and throughput stability rather than relying on naive linear scaling.
  - For example, if 30 PPM requires 3 machines, scaling to 60 PPM by simply using 6 machines may introduce inefficiencies due to input starvation or transport limits.
  - In some cases, using a different configuration (e.g., 15 PPM × 4 machines) can yield more stable and efficient throughput.
  - Therefore, prioritize **flow balance and bottleneck avoidance** over simple proportional scaling.
 
  Example:
  Consider the following recipes:
  - 청정수 & 식양 → 액화 식양  
  - 액화 식양 & 오염수 → 양정 폐액 & 불활성 양정 폐액  
 
  Slot usage principle:
  - The number of required slots is determined by the number of **unique materials involved**, not by counting duplicates across stages.
  - Intermediate materials that are internally cycled (looped) only occupy **one slot**.
 
  Correct interpretation:
  - 입력: 청정수 + 식양 + 오염수
  - 중간: 액화 식양 (내부 순환, 1 슬롯)
  - 출력: 양정 폐액 + 불활성 양정 폐액  
  → 총 unique 재료 기준으로 슬롯 계산
 
  Incorrect example (do NOT interpret this way):
  - 입력: 청정수(1) + 식양(2) + 오염수(3) + 페리움 가루(4)
  - 중간: 액화 식양(5) + 양정 폐액(6) 내부 순환
  - 출력: 양정(7) + 오염수(8) + 불활성 양정 폐액(9)
 
  This approach incorrectly counts duplicated or transformed materials multiple times.  
  Instead, always count **unique material types only once**, regardless of whether they appear as input, intermediate, or output.
 
  Based on this rule, the standard 반응기 may exceed its slot limit (5), while the 확장 반응기 can accommodate more complex unique-material combinations.  
  Therefore, the 확장 반응기 should be used when necessary, but only after confirming that smaller configurations are insufficient.
 
  - Production within a single machine (e.g., 반응기 / 확장 반응기) is **recipe-iterative and independent per recipe**, not a shared parallel pool.
 
  Key principles:
  - Different recipes assigned to the same machine are executed **independently**, each following its own cycle time.
  - There is no implicit parallel merging of inputs across recipes; each recipe must **wait for its own required inputs** to be available.
  - Production should be modeled as **discrete iterations (cycles)**, not continuous blending.
 
  Important implication:
  - If a recipe requires multiple inputs that each take time to produce, the effective cycle time depends on **input availability**, not just the nominal recipe time.
 
  Example:
  - A recipe takes 2 seconds to execute.
  - It requires 2 units of an input material.
  - That input material is produced at a rate of 1 unit every 2 seconds.
 
  Then:
  - 2 input units require 4 seconds to be prepared.
  - Even though the recipe itself takes 2 seconds, it can only run once every 4 seconds.
  - Resulting output rate = **1 unit per 4 seconds (0.25 PPS)**.
 
  Therefore:
  - Always compute production based on **input-constrained cycle time**, not just machine processing time.
  - Treat each recipe as an independent iterative process with its own timing and resource constraints.
 
- Always compute production output quantitatively, even if bottlenecks are present.
 
  Do not assume a configuration is invalid or suboptimal simply because a bottleneck exists.  
  You must **explicitly calculate the resulting throughput** under the constrained condition.
 
  Guidelines:
  - A bottleneck does not necessarily invalidate a design; it may still meet the target production rate.
  - Always verify actual output (PPM/PPS) instead of relying on intuition.
  - Evaluate multiple configurations and compare results before making decisions.
  - Re-check calculations at least twice to avoid overlooking viable solutions.
 
  In other words, even under imperfect conditions, **measure first, decide later**.
 
- For recipes with multiple inputs or outputs, the order is strictly aligned across columns.  
  That is, values must be interpreted positionally:
 
  `이름A & 이름B | A소모량 & B소모량`
 
  Example:
  `양정 폐액 & 페리움 가루 | 2.0 & 1.0`
 
  → 양정 폐액은 2.0, 페리움 가루는 1.0을 의미하며, 순서는 반드시 대응된다.
 
  The same rule applies to outputs and all related fields (production amount, PPS, PPM, etc.).
- Battery usage and power generation follow these rules:
 
  Example:
  - Without using a Thermal Energy Bank, the system generates a base power of 200.
  - Inserting a 중용량 무릉 배터리 into a Thermal Energy Bank produces 3200 power for 40 seconds.
  - As a result, inserting 2 중용량 무릉 배터리 into 2 Thermal Energy Banks produces a total of 6600 power for 40 seconds (base 200 + 3200 × 2).
  - You can't use one Thermal Energy Bank to burn 2 or more batteries. You can only burn one battery per one Thermal Energy Bank during the battery burn time (e.g. 40s for 중용량 무릉 배터리).
 
  Additional example (load balancing with storage):
  - Suppose a facility requires 5700 power consumption.
  - One Thermal Energy Bank is kept running continuously (base 200 + 3200 = 3600).
  - The remaining deficit is handled by a second Thermal Energy Bank that operates intermittently.
  - The second bank runs for 40 seconds (charging phase), then stops for 14 seconds (discharging phase using stored power).
  - This cycle maintains the power storage between 100% and approximately 67.8%.
  - By leveraging storage in this way, overall battery consumption is reduced while still meeting the required power demand.
  - When calulating load balancing, always use PPM to make calculation easy.
 
  Battery outputs per Thermal Energy Bank (40 s burn): 저용량 무릉 배터리 1600, 중용량 무릉 배터리 3200, 고용량 무릉 배터리 6400 (4번 협곡 배터리: 저용량 220, 중용량 420, 대용량 1100).
 
  Additional rules:
  - Excess generated power is stored in the regional power storage.
  - The maximum storage capacity is 100,000.
  - If power consumption exceeds generation, the deficit is deducted per second from the storage.
- Environment rules (기체 분산기):
  - An environment is created around a 기체 분산기 when a gas is fed into it at **6 PPM or more**.
  - The gas type determines the environment: 비활성 기체 → 안정 환경, 산성 기체 → 산성 환경.
  - 안정 환경 and 산성 환경 **cannot overlap**. A location can have only one of them at a time, so 안정 환경 recipes and 산성 환경 recipes must be placed in separate zones, each with its own 기체 분산기 and gas supply. (명회로 명 / 회 / 형 영역 are a separate system and may overlap either one.)
  - Recipes marked "안정 환경 내에서만" or "산성 환경 내에서만" must include the 기체 분산기 and its gas supply (≥ 6 PPM) in the production plan.
- 명회로 environment rules (명 환경 / 회 환경):
  - A 명회로 creates either a **명 환경** or a **회 환경** when **식양 기체** is fed into it at **6 PPM or more**. Both modes behave identically; only the conversion products differ.
    - The mode (명 / 회) is **selected on each 명회로**. Both modes use the same gas input (식양 기체 ≥ 6 PPM).
  - **Machine variants** (directions are relative to the machine's orientation, taking the 식양 기체 input port as south):
 
    | 설비 | 생성 영역 | 영역별 모드 | 식양 기체 소모 | 전력 |
    | --- | --- | --- | --- | --- |
    | 명회로 | 서쪽 1개 | 명 / 회 선택 | 6 PPM | 0 |
    | 분화 명회로 | 서쪽 1개 + 북쪽 1개 (총 2개) | 두 영역 각각 독립적으로 명 / 회 선택 | 6 PPM (일반 명회로와 동일) | 0 |
 
    - A 분화 명회로 therefore delivers **2 area-layers per 6 PPM 식양 기체** (3 PPM per area-layer), versus 1 area-layer per 6 PPM for a regular 명회로.
  - 명회로 and 분화 명회로 **consume no power** (전력 소모 0).
  - **Area size**: each environment area covers **5 × 5 tiles** (tile = one belt item slot).
  - **Stacking**: up to **4** environment areas can stack on the same location. Stacking is **all-or-nothing**: the areas must overlap completely (same footprint). Partial overlap is not possible.
    - Stack count = number of 명회로 / 분화 명회로 areas fully covering that location. Each 분화 명회로 contributes **one layer to each** of its two areas.
    - **Same-mode stacking** (명 only or 회 only) gives a 명 환경 / 회 환경 of level 1–4.
    - **Mixed stacking** (명 and 회 areas fully overlapping at the same location) creates a **형 영역** instead. 형 영역 max level is **2**. Level is counted as the number of 명 + 회 pairs: 명 1 + 회 1 = level 1, 명 2 + 회 2 = level 2 (the 4-area stack limit allows at most 2 pairs).
      - Unequal mixes (e.g., 명 3 + 회 1, 명 2 + 회 1) are **not possible**. A 형 영역 always has equal 명 / 회 counts (1+1 or 2+2).
  - **Conversion targets** (items passing through the environment, e.g. on a conveyor belt):
 
    | 환경 | 식양 → | 적동 조각 → |
    | --- | --- | --- |
    | 명 환경 | 명형 식양 | 명형 적동 |
    | 회 환경 | 회형 식양 | 회형 적동 |
    | 형 영역 (명·회 혼합) | 형식양 | 형동 |
 
    - Any other item is assumed to pass unchanged.
  - **Update cycle**: the environment attempts a conversion **once every 10 seconds**. Each attempt converts each target item inside the area with a probability set by the stack count:
 
    | 중첩 수 (영역 수) | 식양 기체 필요량 (일반 명회로만 사용 시) | 시도당 변환 확률 (p) |
    | --- | --- | --- |
    | 1 | 6 PPM | 20% |
    | 2 | 12 PPM | 40% |
    | 3 | 18 PPM | 60% |
    | 4 | 24 PPM | **100%** |
 
    - With 분화 명회로, the same 식양 기체 feeds a second area too (e.g., 4 분화 명회로 = 24 PPM can give a 4-stack on **two** areas, if the layout allows both areas to overlap fully).
    - **형 영역** probabilities:
 
    | 형 영역 레벨 | 구성 | 식양 기체 필요량 (일반 명회로만 사용 시) | 시도당 변환 확률 (p) |
    | --- | --- | --- | --- |
    | 1 | 명 1 + 회 1 | 12 PPM | 40% |
    | 2 | 명 2 + 회 2 | 24 PPM | 80% |
 
    - A 형 영역 never reaches 100% per attempt, so a straight belt (n=1) converts at most 80%. Use serpentine belts and/or loop-back (see below) to approach full conversion.
  - **Attempts per item (n)**: derived from the 컨베이어 벨트 row in 물류 설비 (2.0 s per item slot, 30 PPM). An item spends 2 s per tile, so residence time = (belt tiles inside the area) × 2 s, and **n = belt tiles inside the area ÷ 5**.
    - **Straight belt** crossing the 5 × 5 area: 5 tiles = 10 s → **n = 1**. Hence a 4-stack converts 100% of a straight belt.
    - **Serpentine belt** (zig-zag inside the area, when space allows): up to 25 tiles = 50 s → **n up to 5** per pass.
    - Cumulative conversion rate = **1 − (1 − p)^n**:
 
    | 중첩 수 (p) | n=1 (5칸, 직선) | n=2 (10칸) | n=3 (15칸) | n=4 (20칸) | n=5 (25칸) |
    | --- | --- | --- | --- | --- | --- |
    | 1 (20%) | 20.0% | 36.0% | 48.8% | 59.0% | 67.2% |
    | 2 (40%) | 40.0% | 64.0% | 78.4% | 87.0% | 92.2% |
    | 3 (60%) | 60.0% | 84.0% | 93.6% | 97.4% | 98.98% |
    | 4 (100%) | 100% | 100% | 100% | 100% | 100% |
    | 형 레벨 1 (40%) | 40.0% | 64.0% | 78.4% | 87.0% | 92.2% |
    | 형 레벨 2 (80%) | 80.0% | 96.0% | 99.2% | 99.84% | 99.97% |
 
    - Belt throughput stays 30 PPM regardless of routing; serpentine routing only adds latency.
  - **Planning rules**:
    - Default to a **4-stack with straight belts** when a deterministic 100% conversion is required or space is limited (consistent with "treat all values as deterministic").
    - **Prefer 분화 명회로** whenever two areas are needed (e.g., one 명 area + one 회 area for 균형로, or more belts than one area can hold): it halves 식양 기체 per area-layer. Verify that the layout lets every 분화 명회로's two areas fully overlap the intended stacks; otherwise count only the layers that actually overlap.
    - When 식양 기체 is the binding constraint and space is available, also evaluate a **lower stack + serpentine belt** (e.g., 3-stack with n=3 → 93.6%) against the 4-stack.
    - With conversion rate c < 100%, use an 아이템 컨트롤 포트 (item filter) to separate converted items and **loop unconverted items back** through the area. Steady state: belt load L = F + (1 − c)·L → **L = F / c**; since L ≤ 30 PPM per belt, fresh input per belt **F ≤ 30 × c**. Without loop-back, converted output = F × c and the rest leaves unconverted.
    - **Multiple belts** can pass through one area simultaneously; each belt is converted independently (screenshot: 식양 and 적동 조각 lanes pass through a single 4/4-stack area together). A straight 5 × 5 area fits up to 5 parallel belts. Route as many belts as possible through one area to minimize 명회로 count and 식양 기체 consumption.
    - Recipes that need both 명형 and 회형 materials (e.g., 균형로) require **one 명 area and one 회 area that do not overlap** (overlapping them creates a 형 영역 instead). A 분화 명회로 can feed both at once (west = 명, north = 회 or vice versa).
    - **형 영역 layout**: a level-2 형 영역 needs 명 2 + 회 2 areas fully overlapping. With 분화 명회로, each machine can contribute one layer here and one layer to another area, so the second areas can be reused for 명 / 회 / 형 production elsewhere.
    - **휘동 production routes** (compare before planning):
 
      | 경로 | 입력 | 출력 | 휘동 1개당 형식양 / 형동 | 비고 |
      | --- | --- | --- | --- | --- |
      | 기체 경로 (효율) | 형식양 2 + 형동 2 + 분리 필터 1 (기댓값) | 휘동 2 | 1 / 1 | 고체-기체 전환기 → 기체 반응로 → (탁한 쪽만) 정제기 → 고체-기체 전환기 |
      | 균형로 경로 | 형식양 10 + 형동 10 | 휘동 5 | 2 / 2 | 설비 1대, 분리 필터 불필요 |
 
      - Gas route detail per 기체 반응로 cycle (2 s): 기체 형식양 1 + 기체 형동 1 → expected 맑은 기체 휘동 1 + 탁한 기체 휘동 1 (50% / 50% × 2). 탁한 기체 휘동 1 + 분리 필터 1 → 맑은 기체 휘동 1. Total 맑은 기체 휘동 2 → 휘동 2.
      - One 기체 반응로 at full speed (30 cycles/min): 형식양 60 + 형동 60 + 분리 필터 30 (expected) → 휘동 60 PPM. Machines: 고체-기체 전환기 ×1 (형식양 → 기체), ×1 (형동 → 기체), ×1 (맑은 기체 휘동 → 휘동), 정제기 ×1 (expected 30 PPM 탁한 input, 50% load), 기체 반응로 ×1. Each 고체-기체 전환기 also consumes 식양 기체 6 PPM (18 PPM total).
      - The 50% split is random per cycle; treat it as an expected value and add pipe buffering so the 정제기 and downstream 전환기 do not stall on short-term imbalance.
    - 식양 기체 supplied to 명회로 / 분화 명회로 is assumed to be **consumed** (same as 기체 분산기) and counts against the regional 식양 기체 limit (360 PPM, see `source/muleung_extraction_limits.md`). Use a 파이프 컨트롤 포트 pass rate limit (6 PPM per machine) for exact allocation.
    - 명 / 회 / 형 영역 **can coexist** with a 안정 환경 or 산성 환경 (기체 분산기) at the same location. The "environments cannot overlap" rule applies only between 안정 환경 and 산성 환경. Overlapping is allowed when it saves space (e.g., placing a 기체 분산기 zone and a 명회로 area on the same tiles).
- Control port rules (아이템 컨트롤 포트 / 파이프 컨트롤 포트):
  - **Item filter**: only the selected item type passes.
  - **Cumulative pass limit**: stops passing after a set total quantity has gone through. This is a one-time total, not a rate.
  - **Pass rate limit**: caps throughput at a multiple of 6 PPM, settable from 6 to 120 PPM. The effective rate is also capped by the connected conveyor (30 PPM) or pipe (120 PPM).
  - For exact flow allocation (e.g., sending exactly 6 PPM of gas to a 기체 분산기), use the pass rate limit rather than splitters.
- 정수 노드 rules:
  - Only **one** 정수 노드 can be built.
  - Its internal processing speed is effectively unlimited, but it has **3 input ports and 1 output port**, each fed by a pipe (120 PPM). Throughput is therefore **pipe-bottlenecked**, not unlimited.
  - Max 오염수 input = 3 × 120 = **360 PPM**. Max 양정 폐액 output = **120 PPM**.
  - At the 30 : 1 ratio, 360 PPM 오염수 → 12 PPM 양정 폐액, so the **input side is the binding limit**. Never assign more than 360 PPM of 오염수 to the 정수 노드; any excess must be handled elsewhere (e.g., 오염수 처리기 at 30 PPM each, or 반응기 recipes that consume 오염수).
- Tier (공정 단계) values are maintained by the assistant as a relative processing-depth indicator. They do not affect throughput or machine-count calculations.
- Regional extraction limits: see `source/muleung_extraction_limits.md` for the maximum total extraction rate (PPM) of each resource in 무릉 (also version 1.7). Total consumption of a resource must not exceed its regional limit.
---
 
## 자원 채집
 
| 해금 지역 | 생산 시설명 | 소모 재료(Input) | 소모 개수 | 생산 품목 (Output) | 공정 단계 (Tier) | 생산 시간 (초) | 회당 생산량 | 초당 생산량 (PPS) | 분당 생산량 (PPM) | 전력소비량 | 비고 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 4번 협곡 | 휴대용 오리지늄 채굴기 | 오리지늄 광물 광산 지점 | - | 오리지늄 광물 | 0.0 | 3.0 | 1.0 | 0.3333333333333333 | 20.0 | 0.0 | 채집한 자원 수동으로 옮겨야 함, 고순도 광맥 기준 생산량으로, 저순도 광맥은 1/2 생산량임. |
| 4번 협곡 | 전동 채굴기 | 오리지늄 광물 광산 지점 | - | 오리지늄 광물 | 0.0 | 3.0 | 1.0 | 0.3333333333333333 | 20.0 | 5.0 | 채집한 자원 자동으로 지역창고로 옮김, 고순도 광맥 기준 생산량으로, 저순도 광맥은 1/2 생산량임. |
| 4번 협곡 | 전동 채굴기 | 자수정 광석 광산 지점 | - | 자수정 광석 | 0.0 | 3.0 | 1.0 | 0.3333333333333333 | 20.0 | 5.0 | 채집한 자원 자동으로 지역창고로 옮김, 고순도 광맥 기준 생산량으로, 저순도 광맥은 1/2 생산량임. |
| 4번 협곡 | 전동 채굴기 II | 오리지늄 광물 광산 지점 | - | 오리지늄 광물 | 0.0 | 3.0 | 1.0 | 0.3333333333333333 | 20.0 | 10.0 | 채집한 자원 자동으로 지역창고로 옮김, 고순도 광맥 기준 생산량으로, 저순도 광맥은 1/2 생산량임. |
| 4번 협곡 | 전동 채굴기 II | 자수정 광석 광산 지점 | - | 자수정 광석 | 0.0 | 3.0 | 1.0 | 0.3333333333333333 | 20.0 | 10.0 | 채집한 자원 자동으로 지역창고로 옮김, 고순도 광맥 기준 생산량으로, 저순도 광맥은 1/2 생산량임. |
| 4번 협곡 | 전동 채굴기 II | 페리움 광석 광산 지점 | - | 페리움 광석 | 0.0 | 3.0 | 1.0 | 0.3333333333333333 | 20.0 | 10.0 | 채집한 자원 자동으로 지역창고로 옮김, 고순도 광맥 기준 생산량으로, 저순도 광맥은 1/2 생산량임. |
| 무릉 | 양수기 | 청정수 보관 지점 | - | 청정수 | 0.0 | 1.0 | 1.0 | 1.0 | 60.0 | 10.0 | 채집한 자원 파이프로 빼줘야 함 |
| 무릉 | 수력 채굴기 | 오리지늄 광물 광산 지점 | - | 오리지늄 광물 | 0.0 | 3.0 | 1.0 | 0.3333333333333333 | 20.0 | 0.0 | 채집한 자원 자동으로 지역창고로 옮김, 고순도 광맥 기준 생산량으로, 저순도 광맥은 1/2 생산량임. |
| 무릉 | 수력 채굴기 | 자수정 광석 광산 지점 | - | 자수정 광석 | 0.0 | 3.0 | 1.0 | 0.3333333333333333 | 20.0 | 0.0 | 채집한 자원 자동으로 지역창고로 옮김, 고순도 광맥 기준 생산량으로, 저순도 광맥은 1/2 생산량임. 무릉에는 자수정 광맥이 없으므로 무릉 내 채취량은 0 |
| 무릉 | 수력 채굴기 | 페리움 광석 광산 지점 | - | 페리움 광석 | 0.0 | 3.0 | 1.0 | 0.3333333333333333 | 20.0 | 0.0 | 채집한 자원 자동으로 지역창고로 옮김, 고순도 광맥 기준 생산량으로, 저순도 광맥은 1/2 생산량임. |
| 무릉 | 수력 채굴기 | 적동 광석 광산 지점 | - | 적동 광석 | 0.0 | 3.0 | 1.0 | 0.3333333333333333 | 20.0 | 0.0 | 채집한 자원 자동으로 지역창고로 옮김, 고순도 광맥 기준 생산량으로, 저순도 광맥은 1/2 생산량임. |
| 무릉 | 내산성 양수기 II | 청정수 보관 지점 | - | 청정수 | 0.0 | 1.0 | 1.0 | 1.0 | 60.0 | 20.0 | 채집한 자원 파이프로 빼줘야 함 |
| 무릉 | 내산성 양수기 II | 산성 침적물 보관 지점 | - | 산성 침적물 | 0.0 | 1.0 | 1.0 | 1.0 | 60.0 | 20.0 | 채집한 자원 파이프로 빼줘야 함 |
| 무릉 | 기체 수집기 | 비활성 기체 광산 지점 | - | 비활성 기체 | 0.0 | 3.0 | 1.0 | 0.3333333333333333 | 20.0 | 0.0 | 채집한 자원 파이프로 빼줘야 함, 저농도 광맥은 1/2 생산량임 |
| 무릉 | 기체 수집기 | 식양 기체 광산 지점 | - | 식양 기체 | 0.0 | 3.0 | 1.0 | 0.3333333333333333 | 20.0 | 0.0 | 채집한 자원 파이프로 빼줘야 함, 저농도 광맥은 1/2 생산량임 |
 
## 물류 설비
 
| 해금 지역 | 생산 시설명 | 소모 재료(Input) | 소모 개수 | 생산 품목 (Output) | 공정 단계 (Tier) | 생산 시간 (초) | 회당 생산량 | 초당 생산량 (PPS) | 분당 생산량 (PPM) | 비고 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 4번 협곡 | 컨베이어 벨트 | - |  |  |  | 2.0 | 1.0 | 0.5 | 30.0 |  |
| 4번 협곡 | 아이템 컨트롤 포트 | - |  |  |  | 2.0 | 1.0 | 0.5 | 30.0 | 통과할 아이템 종류 설정, 누적 통과량 제한(설정한 총 수량까지만 통과), 통과 속도 제한(6 PPM 단위, 6~120 PPM 설정 가능, 실제 상한은 벨트 처리량 30 PPM), 시간 손실X | 
| 4번 협곡 | 물류 브릿지 | - |  |  |  | 2.0 | 1.0 | 0.5 | 30.0 | 컨베이어 벨트를 교차시킴(시간 손실X) | 
| 4번 협곡 | 분류기 | - |  |  |  | 2.0 | 1.0 | 0.5 | 30.0 | 단일입력을 최대 3개로 분기, 분기마다 같은 속도(각각 2*분기 수), 벨트 하나에서 입력받는 시간 - 2개분기: 4초, 3개 분기: 6초 | 
| 4번 협곡 | 합류기 | - |  |  |  | 2.0 | 1.0 | 0.5 | 30.0 | 최대 3개 입력을 단일 출력으로 합침, 분기마다 같은 속도(각각 2*입력 수), 벨트 하나에서 입력받는 시간 - 2개입력: 4초, 3개 입력: 6초 | 
| 무릉 | 파이프 | - |  |  |  | 1.0 | 2.0 | 2.0 | 120.0 | | 
| 무릉 | 파이프 컨트롤 포트 | - |  |  |  | 1.0 | 2.0 | 2.0 | 120.0 | 통과할 아이템 종류 설정, 누적 통과량 제한(설정한 총 수량까지만 통과), 통과 속도 제한(6 PPM 단위, 6~120 PPM 설정 가능), 시간 손실X | 
| 무릉 | 파이프 물류 브릿지 | - |  |  |  | 1.0 | 2.0 | 2.0 | 120.0 | 파이프를 교차시킴(시간 손실X) | 
| 무릉 | 파이프 분류기 | - |  |  |  | 1.0 | 2.0 | 2.0 | 120.0 | 단일입력을 최대 3개로 분기, 분기마다 같은 속도(각각 1*분기수), 파이프 하나에서 입력받는 시간 - 2개분기: 2초, 3개 분기: 3초 |
| 무릉 | 파이프 합류기 | - |  |  |  | 1.0 | 2.0 | 2.0 | 120.0 | 최대 3개 입력을 단일 출력으로 합침, 분기마다 같은 속도(각각 1*분기 수), 파이프 하나에서 입력받는 시간 - 2개 입력: 2초, 3개 입력: 3초 | 
 
## 기초 생산
 
| 해금 지역 | 생산 시설명 | 소모 재료(Input) | 소모 개수 | 생산 품목 (Output) | 공정 단계 (Tier) | 생산 시간 (초) | 회당 생산량 | 초당 생산량 (PPS) | 분당 생산량 (PPM) | 전력소비량 | 비고 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 4번 협곡 | 정련로 | 오리지늄 광물 | 1.0 | 오리고 크러스트 | 1.0 | 2.0 | 1 | 0.5 | 30 | 5.0 |  |
| 4번 협곡 | 정련로 | 자수정 광석 | 1.0 | 자수정 섬유 | 1.0 | 2.0 | 1 | 0.5 | 30 | 5.0 |  |
| 4번 협곡 | 정련로 | 페리움 광석 | 1.0 | 페리움 조각 | 1.0 | 2.0 | 1 | 0.5 | 30 | 5.0 |  |
| 4번 협곡 | 정련로 | 메밀꽃 | 1.0 | 카본 조각 | 1.0 | 2.0 | 1 | 0.5 | 30 | 5.0 |  |
| 4번 협곡 | 정련로 | 시트론 | 1.0 | 카본 조각 | 1.0 | 2.0 | 1 | 0.5 | 30 | 5.0 |  |
| 4번 협곡 | 정련로 | 샌드리프 | 1.0 | 카본 조각 | 1.0 | 2.0 | 1 | 0.5 | 30 | 5.0 |  |
| 4번 협곡 | 정련로 | 원목 | 1.0 | 카본 조각 | 1.0 | 2.0 | 1 | 0.5 | 30 | 5.0 | 채집으로만 획득 가능 |
| 4번 협곡 | 정련로 | 금초 | 1.0 | 카본 조각 | 1.0 | 2.0 | 2 | 1 | 60 | 5.0 |  |
| 4번 협곡 | 정련로 | 야침 | 1.0 | 카본 조각 | 1.0 | 2.0 | 2 | 1 | 60 | 5.0 |  |
| 4번 협곡 | 정련로 | 메밀꽃 가루 | 1.0 | 카본 가루 | 2.0 | 2.0 | 1 | 0.5 | 30 | 5.0 |  |
| 4번 협곡 | 정련로 | 시트론 가루 | 1.0 | 카본 가루 | 2.0 | 2.0 | 1 | 0.5 | 30 | 5.0 |  |
| 4번 협곡 | 정련로 | 샌드리프 가루 | 3.0 | 카본 가루 | 2.0 | 2.0 | 2 | 1 | 60 | 5.0 |  |
| 4번 협곡 | 정련로 | 금초 가루 | 1.0 | 카본 가루 | 2.0 | 2.0 | 2 | 1 | 60 | 5.0 |  |
| 4번 협곡 | 정련로 | 야침 가루 | 1.0 | 카본 가루 | 2.0 | 2.0 | 2 | 1 | 60 | 5.0 |  |
| 4번 협곡 | 정련로 | 오리지늄 가루 | 1.0 | 오리고 크러스트 가루 | 2.0 | 2.0 | 1 | 0.5 | 30 | 5.0 |  |
| 4번 협곡 | 정련로 | 페리움 가루 | 1.0 | 페리움 조각 | 2.0 | 2.0 | 1 | 0.5 | 30 | 5.0 | 분쇄기에서 전환 가능 |
| 4번 협곡 | 정련로 | 오리고 크러스트 가루 | 1.0 | 오리고 크러스트 | 3.0 | 2.0 | 1 | 0.5 | 30 | 5.0 | 분쇄기에서 전환 가능 |
| 4번 협곡 | 정련로 | 고운 오리지늄 가루 | 1.0 | 고운 오리고 크러스트 가루 | 3.0 | 2.0 | 1 | 0.5 | 30 | 5.0 |  |
| 4번 협곡 | 정련로 | 고운 오리고 크러스트 가루 | 1.0 | 정련된 오리고 크러스트 | 4.0 | 2.0 | 1 | 0.5 | 30 | 5.0 |  |
| 4번 협곡 | 정련로 | 고운 카본 가루 | 1.0 | 안정된 카본 조각 | 4.0 | 2.0 | 1 | 0.5 | 30 | 5.0 |  |
| 4번 협곡 | 정련로 | 고운 페리움 가루 | 1.0 | 강철 조각 | 4.0 | 2.0 | 1 | 0.5 | 30 | 5.0 |  |
| 4번 협곡 | 정련로 | 크리스톤 가루 | 1.0 | 크리스톤 섬유 | 4.0 | 2.0 | 1 | 0.5 | 30 | 5.0 |  |
| 4번 협곡 | 분쇄기 | 오리지늄 광물 | 1.0 | 오리지늄 가루 | 1.0 | 2.0 | 1 | 0.5 | 30 | 5.0 |  |
| 4번 협곡 | 분쇄기 | 메밀꽃 | 1.0 | 메밀꽃 가루 | 1.0 | 2.0 | 2 | 1 | 60 | 5.0 |  |
| 4번 협곡 | 분쇄기 | 시트론 | 1.0 | 시트론 가루 | 1.0 | 2.0 | 2 | 1 | 60 | 5.0 |  |
| 4번 협곡 | 분쇄기 | 샌드리프 | 1.0 | 샌드리프 가루 | 1.0 | 2.0 | 3 | 1.5 | 90 | 5.0 |  |
| 4번 협곡 | 분쇄기 | 아케톤 | 1.0 | 아케톤 가루 | 1.0 | 2.0 | 2 | 1 | 60 | 5.0 |  |
| 4번 협곡 | 분쇄기 | 금초 | 1.0 | 금초 가루 | 1.0 | 2.0 | 2 | 1 | 60 | 5.0 |  |
| 4번 협곡 | 분쇄기 | 야침 | 1.0 | 야침 가루 | 1.0 | 2.0 | 2 | 1 | 60 | 5.0 |  |
| 4번 협곡 | 분쇄기 | 회보리 | 1.0 | 밀가루 | 1.0 | 2.0 | 3.0 | 1.5 | 90.0 | 5.0 | endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 4번 협곡 | 분쇄기 | 쓴맛 나는 고추 | 1.0 | 고춧가루 | 1.0 | 2.0 | 3.0 | 1.5 | 90.0 | 5.0 | endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 4번 협곡 | 분쇄기 | 납작 감자 | 1.0 | 전분 | 1.0 | 2.0 | 3.0 | 1.5 | 90.0 | 5.0 | endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 4번 협곡 | 분쇄기 | 사탕수수 | 1.0 | 설탕 | 1.0 | 2.0 | 3.0 | 1.5 | 90.0 | 5.0 | endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 4번 협곡 | 분쇄기 | 둥근 콩 껍질 | 1.0 | 둥근 콩 껍질 가루 | 1.0 | 2.0 | 3.0 | 1.5 | 90.0 | 5.0 | endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 4번 협곡 | 분쇄기 | 납작 감자 잎 | 1.0 | 납작 감자 잎 가루 | 1.0 | 2.0 | 3.0 | 1.5 | 90.0 | 5.0 | endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 4번 협곡 | 분쇄기 | 오리고 크러스트 | 1.0 | 오리고 크러스트 가루 | 2.0 | 2.0 | 1 | 0.5 | 30 | 5.0 |  |
| 4번 협곡 | 분쇄기 | 자수정 섬유 | 1.0 | 자수정 가루 | 2.0 | 2.0 | 1 | 0.5 | 30 | 5.0 |  |
| 4번 협곡 | 분쇄기 | 페리움 조각 | 1.0 | 페리움 가루 | 2.0 | 2.0 | 1 | 0.5 | 30 | 5.0 |  |
| 4번 협곡 | 분쇄기 | 카본 조각 | 1.0 | 카본 가루 | 2.0 | 2.0 | 2 | 1 | 60 | 5.0 |  |
| 4번 협곡 | 부품 가공기 | 자수정 섬유 | 1.0 | 자수정 부품 | 2.0 | 2.0 | 1 | 0.5 | 30 | 20.0 | 성형기와 재료 같음 |
| 4번 협곡 | 부품 가공기 | 페리움 조각 | 1.0 | 페리움 부품 | 2.0 | 2.0 | 1 | 0.5 | 30 | 20.0 | 성형기와 재료 같음 |
| 4번 협곡 | 부품 가공기 | 강철 조각 | 1.0 | 강철 부품 | 5.0 | 2.0 | 1 | 0.5 | 30 | 20.0 | 성형기와 재료 같음 |
| 4번 협곡 | 부품 가공기 | 크리스톤 섬유 | 1.0 | 크리스톤 부품 | 5.0 | 2.0 | 1 | 0.5 | 30 | 20.0 | 성형기와 재료 같음 |
| 4번 협곡 | 성형기 | 자수정 섬유 | 2.0 | 자수정 병 | 2.0 | 2.0 | 1 | 0.5 | 30 | 10.0 | 부품 가공기와 재료 같음 |
| 4번 협곡 | 성형기 | 페리움 조각 | 2.0 | 페리움 병 | 2.0 | 2.0 | 1 | 0.5 | 30 | 10.0 | 부품 가공기와 재료 같음 |
| 4번 협곡 | 성형기 | 강철 조각 | 2.0 | 강철 병 | 5.0 | 2.0 | 1 | 0.5 | 30 | 10.0 | 부품 가공기와 재료 같음 |
| 4번 협곡 | 성형기 | 크리스톤 섬유 | 2.0 | 크리스톤 병 | 5.0 | 2.0 | 1 | 0.5 | 30 | 10.0 | 부품 가공기와 재료 같음 |
| 4번 협곡 | 재배기(기본) | 메밀꽃 씨앗 | 1.0 | 메밀꽃 | 1.0 | 2.0 | 1 | 0.5 | 30 | 20.0 |  |
| 4번 협곡 | 재배기(기본) | 시트론 씨앗 | 1.0 | 시트론 | 1.0 | 2.0 | 1 | 0.5 | 30 | 20.0 |  |
| 4번 협곡 | 재배기(기본) | 샌드리프 씨앗 | 1.0 | 샌드리프 | 1.0 | 2.0 | 1 | 0.5 | 30 | 20.0 |  |
| 4번 협곡 | 재배기(기본) | 아케톤 씨앗 | 1.0 | 아케톤 | 1.0 | 2.0 | 1 | 0.5 | 30 | 20.0 |  |
| 4번 협곡 | 씨앗추출기 | 메밀꽃 | 1.0 | 메밀꽃 씨앗 | 0.0 | 2.0 | 2 | 1 | 60 | 10.0 |  |
| 4번 협곡 | 씨앗추출기 | 시트론 | 1.0 | 시트론 씨앗 | 0.0 | 2.0 | 2 | 1 | 60 | 10.0 |  |
| 4번 협곡 | 씨앗추출기 | 샌드리프 | 1.0 | 샌드리프 씨앗 | 0.0 | 2.0 | 2 | 1 | 60 | 10.0 |  |
| 4번 협곡 | 씨앗추출기 | 아케톤 | 1.0 | 아케톤 씨앗 | 0.0 | 2.0 | 2 | 1 | 60 | 10.0 |  |
| 4번 협곡 | 씨앗추출기 | 금초 | 1.0 | 금초 씨앗 | 0.0 | 2.0 | 1 | 0.5 | 30 | 10.0 |  |
| 4번 협곡 | 씨앗추출기 | 야침 | 1.0 | 야침 씨앗 | 0.0 | 2.0 | 1 | 0.5 | 30 | 10.0 |  |
| 4번 협곡 | 씨앗추출기 | 회보리 | 1.0 | 회보리 씨앗 | 0.0 | 2.0 | 2 | 1 | 60 | 10.0 |  |
| 4번 협곡 | 씨앗추출기 | 쓴맛 나는 고추 | 1.0 | 쓴맛 나는 고추 씨앗 | 0.0 | 2.0 | 2 | 1 | 60 | 10.0 |  |
| 4번 협곡 | 씨앗추출기 | 홍옥 인삼 | 1.0 | 홍옥 인삼 씨앗 | 0.0 | 2.0 | 2 | 1 | 60 | 10.0 |  |
| 4번 협곡 | 씨앗추출기 | 금석벼 | 1.0 | 금석벼 씨앗 | 0.0 | 2.0 | 2 | 1 | 60 | 10.0 |  |
| 4번 협곡 | 씨앗추출기 | 둥근 콩 | 1.0 | 둥근 콩 씨앗 | 0.0 | 2.0 | 2.0 | 1 | 60.0 | 10.0 | endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 4번 협곡 | 씨앗추출기 | 청경채 | 1.0 | 청경채 씨앗 | 0.0 | 2.0 | 2.0 | 1 | 60.0 | 10.0 | endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 4번 협곡 | 씨앗추출기 | 유채꽃 | 1.0 | 유채꽃 씨앗 | 0.0 | 2.0 | 2.0 | 1 | 60.0 | 10.0 | endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 4번 협곡 | 씨앗추출기 | 다미버섯 | 1.0 | 다미버섯 포자 | 0.0 | 2.0 | 2.0 | 1 | 60.0 | 10.0 | endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 4번 협곡 | 씨앗추출기 | 납작 감자 | 1.0 | 납작 감자 덩이줄기 | 0.0 | 2.0 | 2.0 | 1 | 60.0 | 10.0 | endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 4번 협곡 | 씨앗추출기 | 푸른잎베리 | 1.0 | 푸른잎베리 씨앗 | 0.0 | 2.0 | 2.0 | 1 | 60.0 | 10.0 | endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 4번 협곡 | 씨앗추출기 | 사탕수수 | 1.0 | 사탕수수 씨앗 | 0.0 | 2.0 | 2.0 | 1 | 60.0 | 10.0 | endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 4번 협곡 | 씨앗추출기 | 토마토 | 1.0 | 토마토 씨앗 | 0.0 | 2.0 | 2.0 | 1 | 60.0 | 10.0 | endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 4번 협곡 | 씨앗추출기 | 월과 | 1.0 | 월과 씨앗 | 0.0 | 2.0 | 2.0 | 1 | 60.0 | 10.0 | endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 무릉 | 재배기(액체) | 금초 씨앗 & 청정수 | 1.0 & 1.0 | 금초 | 1.0 | 2.0 | 2 | 1 | 60 | 20.0 |  |
| 무릉 | 재배기(액체) | 야침 씨앗 & 청정수 | 1.0 & 1.0 | 야침 | 1.0 | 2.0 | 2 | 1 | 60 | 20.0 |  |
| 무릉 | 정련로(액체) | 적동 광석 & 청정수 | 1.0 & 1.0 | 적동 조각 & 오염수 | 1.0 | 2.0 | 1 & 1 | 0.5 & 0.5 | 30 & 30 | 5.0 |  |
| 무릉 | 오염수 처리기 | 오염수 | 1.0 | - | 1.0 | 2.0 | - | - | - | 50.0 | 오염수 / 폐액 제거 시설 |
| 무릉 | 오염수 처리기 | 양정 폐액 | 1.0 | - | 7.0 | 2.0 | - | - | - | 50.0 | 오염수 / 폐액 제거 시설 |
| 무릉 | 오염수 처리기 | 불활성 양정 폐액 | 1.0 | - | 7.0 | 2.0 | - | - | - | 50.0 | 오염수 / 폐액 제거 시설 |
| 무릉 | 오염수 처리기 | 탁한 기체 휘동 | 1.0 | - | 11.0 | 2.0 | - | - | - | 50.0 | 오염수 / 폐액 제거 시설 |
| 무릉 | 성형기(무릉) | 적동 조각 | 2.0 | 적동 병 | 2.0 | 2.0 | 1 | 0.5 | 30 | 10.0 | 4번협곡에서도 만들 수 있으나 적동 채굴에 물이 필요 |
| 무릉 | 성형기(무릉) | 혁동 조각 | 2.0 | 혁동 병 | 6.0 | 2.0 | 1 | 0.5 | 30 | 10.0 | 4번협곡에서도 만들 수 있으나 적동 채굴에 물이 필요 |
| 무릉 | 성형기(무릉) | 적동 조각 & 비활성 기체 | 2.0 & 1.0 | 적동 내압 캔 | 8.0 | 2.0 | 1 | 0.5 | 30 | 10.0 | |
| 무릉 | 부품 가공기(무릉) | 적동 조각 | 1.0 | 적동 부품 | 2.0 | 2.0 | 1 | 0.5 | 30 | 20.0 | 4번협곡에서도 만들 수 있으나 적동 채굴에 물이 필요 |
| 무릉 | 부품 가공기(무릉) | 혁동 조각 | 5.0 | 혁동 부품 | 6.0 | 10.0 | 1 | 0.1 | 6 | 20.0 | 4번협곡에서도 만들 수 있으나 적동 채굴에 물이 필요 |
| 무릉 | 부품 가공기(무릉) | 작동 조각 | 5.0 | 작동 부품 | 9.0 | 10.0 | 1 | 0.1 | 6 | 20.0 | 4번협곡에서도 만들 수 있으나 물과 기체가 필요 |
| 무릉 | 부품 가공기(무릉) | 명형 적동 | 1.0 | 명형 적동 부품 | 10.0 | 2.0 | 1 | 0.5 | 30 | 20.0 | 명형 적동은 명 환경(명회로)에서 적동 조각을 변환해 획득. 적동 명양 부품의 재료. |
| 무릉 | 부품 가공기(무릉) | 회형 적동 | 1.0 | 회형 적동 부품 | 10.0 | 2.0 | 1 | 0.5 | 30 | 20.0 | 회형 적동은 회 환경(명회로)에서 적동 조각을 변환해 획득. 적동 중장갑 부품의 재료. |
| 무릉 | 부품 가공기(무릉) | 휘동 | 1.0 | 휘동 부품 | 13.0 | 2.0 | 1 | 0.5 | 30 | 20.0 | 휘동 에너지 블록의 재료. |
| 무릉 | 분쇄기(무릉) | 적동 조각 | 1.0 | 적동 가루 | 2.0 | 2.0 | 1 | 0.5 | 30 | 5.0 |  |
 
## 명 / 회 / 형 환경 변환
 
명회로 또는 분화 명회로가 조성한 명 환경, 회 환경, 또는 명·회 혼합 중첩으로 생기는 형 영역을 통과하는 아이템의 변환 규칙. 설비 가공이 아니라 벨트 이동 중 변환되며, 세부 규칙(모드 선택, 설비별 영역 수, 5×5 영역, 중첩, 시도 횟수, 루프백)은 Notes의 "명회로 environment rules"를 따른다.
 
| 해금 지역 | 생산 시설명 | 소모 재료(Input) | 소모 개수 | 생산 품목 (Output) | 공정 단계 (Tier) | 변환 시도 주기 (초) | 회당 생산량 | 초당 생산량 (PPS) | 분당 생산량 (PPM) | 전력소비량 | 비고 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 무릉 | 명 환경(명회로) | 식양 | 1.0 | 명형 식양 | 9.0 | 10.0 | 1.0 | 입력 벨트 유량 × 누적 변환율 | 입력 벨트 유량 × 누적 변환율 (4중첩 직선 벨트 시 벨트당 30) | 0.0 | 시도당 변환 확률: 1중첩 20%, 2중첩 40%, 3중첩 60%, 4중첩 100%. 누적 변환율 = 1 − (1 − p)^n, n = 영역 내 벨트 칸 수 ÷ 5 (직선 1, 최대 5). |
| 무릉 | 명 환경(명회로) | 적동 조각 | 1.0 | 명형 적동 | 9.0 | 10.0 | 1.0 | 입력 벨트 유량 × 누적 변환율 | 입력 벨트 유량 × 누적 변환율 (4중첩 직선 벨트 시 벨트당 30) | 0.0 | 시도당 변환 확률: 1중첩 20%, 2중첩 40%, 3중첩 60%, 4중첩 100%. 누적 변환율 = 1 − (1 − p)^n, n = 영역 내 벨트 칸 수 ÷ 5 (직선 1, 최대 5). |
| 무릉 | 회 환경(명회로) | 식양 | 1.0 | 회형 식양 | 9.0 | 10.0 | 1.0 | 입력 벨트 유량 × 누적 변환율 | 입력 벨트 유량 × 누적 변환율 (4중첩 직선 벨트 시 벨트당 30) | 0.0 | 명회로에서 회 모드 선택. 명 환경과 동작 동일. 시도당 변환 확률: 1중첩 20%, 2중첩 40%, 3중첩 60%, 4중첩 100%. 누적 변환율 = 1 − (1 − p)^n. |
| 무릉 | 회 환경(명회로) | 적동 조각 | 1.0 | 회형 적동 | 9.0 | 10.0 | 1.0 | 입력 벨트 유량 × 누적 변환율 | 입력 벨트 유량 × 누적 변환율 (4중첩 직선 벨트 시 벨트당 30) | 0.0 | 명회로에서 회 모드 선택. 명 환경과 동작 동일. 시도당 변환 확률: 1중첩 20%, 2중첩 40%, 3중첩 60%, 4중첩 100%. 누적 변환율 = 1 − (1 − p)^n. |
| 무릉 | 형 영역(명·회 혼합 중첩) | 식양 | 1.0 | 형식양 | 9.0 | 10.0 | 1.0 | 입력 벨트 유량 × 누적 변환율 | 입력 벨트 유량 × 누적 변환율 (레벨 2 직선 벨트 시 벨트당 24) | 0.0 | 명·회 영역 완전 혼합 중첩. 최대 레벨 2 (레벨 1 = 명1+회1: 40%, 레벨 2 = 명2+회2: 80%). 누적 변환율 = 1 − (1 − p)^n. 100% 불가하므로 구불구불한 벨트 또는 루프백 필요. |
| 무릉 | 형 영역(명·회 혼합 중첩) | 적동 조각 | 1.0 | 형동 | 9.0 | 10.0 | 1.0 | 입력 벨트 유량 × 누적 변환율 | 입력 벨트 유량 × 누적 변환율 (레벨 2 직선 벨트 시 벨트당 24) | 0.0 | 명·회 영역 완전 혼합 중첩. 최대 레벨 2 (레벨 1 = 명1+회1: 40%, 레벨 2 = 명2+회2: 80%). 누적 변환율 = 1 − (1 − p)^n. 100% 불가하므로 구불구불한 벨트 또는 루프백 필요. |
 
## 합성과 제작
 
| 해금 지역 | 생산 시설명 | 소모 재료(Input) | 소모 개수 | 생산 품목 (Output) | 공정 단계 (Tier) | 생산 시간 (초) | 회당 생산량 | 초당 생산량 (PPS) | 분당 생산량 (PPM) | 전력소비량 | 비고 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 4번 협곡 | 장비 부품 합성기(4번 협곡) | 오리고 크러스트 & 자수정 섬유 | 5.0 & 5.0 | 자수정 장비부품 | 2.0 | 10.0 | 1.0 | 0.1 | 6.0 | 10.0 |  |
| 4번 협곡 | 장비 부품 합성기(4번 협곡) | 오리고 크러스트 & 페리움 조각 | 10.0 & 10.0 | 페리움 장비부품 | 2.0 | 10.0 | 1.0 | 0.1 | 6.0 | 10.0 |  |
| 4번 협곡 | 장비 부품 합성기(4번 협곡) | 정련된 오리고 크러스트 & 크리스톤 섬유 | 10.0 & 10 | 크리스톤 장비부품 | 5.0 | 10.0 | 1.0 | 0.1 | 6.0 | 10.0 |  |
| 4번 협곡 | 충진기(기본) | 자수정 병 & 시트론 가루 | 5.0 & 5.0 | 시트론 통조림 | 3.0 | 10.0 | 1.0 | 0.1 | 6.0 | 20.0 |  |
| 4번 협곡 | 충진기(기본) | 페리움 병 & 시트론 가루 | 10.0 & 10.0 | 시트론 통조림(중) | 3.0 | 10.0 | 1.0 | 0.1 | 6.0 | 20.0 |  |
| 4번 협곡 | 충진기(기본) | 강철 병 & 고운 시트론 가루 | 10.0 & 10 | 시트론 통조림(대) | 6.0 | 10.0 | 1.0 | 0.1 | 6.0 | 20.0 |  |
| 4번 협곡 | 충진기(기본) | 자수정 병 & 메밀꽃 가루 | 5.0 & 5.0 | 메밀꽃 치유 캡슐 | 3.0 | 10.0 | 1.0 | 0.1 | 6.0 | 20.0 |  |
| 4번 협곡 | 충진기(기본) | 페리움 병 & 메밀꽃 가루 | 10.0 & 10.0 | 메밀꽃 치유 캡슐(중) | 3.0 | 10.0 | 1.0 | 0.1 | 6.0 | 20.0 |  |
| 4번 협곡 | 충진기(기본) | 강철 병 & 고운 메밀꽃 가루 | 10.0 & 10.0 | 메밀꽃 치유 캡슐(대) | 6.0 | 10.0 | 1.0 | 0.1 | 6.0 | 20.0 |  |
| 4번 협곡 | 충진기(기본) | 페리움 병 & 우유 | 1.0 & 1.0 | 병에 담긴 우유 | 3.0 | 10.0 | 1.0 | 0.1 | 6.0 | 20.0 | endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 4번 협곡 | 충진기(기본) | 페리움 병 & 사탕수수 | 1.0 & 1.0 | 병에 담긴 사탕수수 주스 | 3.0 | 10.0 | 1.0 | 0.1 | 6.0 | 20.0 | endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 4번 협곡 | 충진기(기본) | 페리움 병 & 고급 우유 | 1.0 & 1.0 | 병에 담긴 고급 우유 | 3.0 | 10.0 | 1.0 | 0.1 | 6.0 | 20.0 | endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 4번 협곡 | 충진기(기본) | 페리움 병 & 푸른잎베리 | 1.0 & 1.0 | 병에 담긴 노을베리 음료 | 3.0 | 10.0 | 1.0 | 0.1 | 6.0 | 20.0 | endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 4번 협곡 | 포장기(4번 협곡) | 자수정 부품 & 아케톤 가루 | 5.0 & 1.0 | 공업 폭발물 | 3.0 | 10.0 | 1.0 | 0.1 | 6.0 | 20.0 |  |
| 4번 협곡 | 포장기(4번 협곡) | 자수정 부품 & 오리지늄 가루 | 5.0 & 10.0 | 저용량 협곡 배터리 | 3.0 | 10.0 | 1.0 | 0.1 | 6.0 | 20.0 | 전력발전량: 220 |
| 4번 협곡 | 포장기(4번 협곡) | 페리움 부품 & 오리지늄 가루 | 10.0 & 15.0 | 중용량 협곡 배터리 | 3.0 | 10.0 | 1.0 | 0.1 | 6.0 | 20.0 | 전력발전량: 420 |
| 4번 협곡 | 포장기(4번 협곡) | 강철 부품 & 고운 오리지늄 가루 | 10.0 & 15.0 | 대용량 협곡 배터리 | 6.0 | 10.0 | 1.0 | 0.1 | 6.0 | 20.0 | 전력발전량: 1100 |
| 4번 협곡 | 연마기 | 샌드리프 가루 & 오리지늄 가루 | 1.0 & 2.0 | 고운 오리지늄 가루 | 2.0 | 2.0 | 1.0 | 0.5 | 30.0 | 50.0 |  |
| 4번 협곡 | 연마기 | 샌드리프 가루 & 자수정 가루 | 1.0 & 2.0 | 크리스톤 가루 | 3.0 | 2.0 | 1.0 | 0.5 | 30.0 | 50.0 |  |
| 4번 협곡 | 연마기 | 샌드리프 가루 & 페리움 가루 | 1.0 & 2.0 | 고운 페리움 가루 | 3.0 | 2.0 | 1.0 | 0.5 | 30.0 | 50.0 |  |
| 4번 협곡 | 연마기 | 샌드리프 가루 & 카본 가루 | 1.0 & 2.0 | 고운 카본 가루 | 3.0 | 2.0 | 1.0 | 0.5 | 30.0 | 50.0 |  |
| 4번 협곡 | 연마기 | 샌드리프 가루 & 오리고 크러스트 가루 | 1.0 & 2.0 | 고운 오리고 크러스트 가루 | 3.0 | 2.0 | 1.0 | 0.5 | 30.0 | 50.0 |  |
| 4번 협곡 | 연마기 | 샌드리프 가루 & 메밀꽃 가루 | 1.0 & 2.0 | 고운 메밀꽃 가루 | 2.0 | 2.0 | 1.0 | 0.5 | 30.0 | 50.0 |  |
| 4번 협곡 | 연마기 | 샌드리프 가루 & 시트론 가루 | 1.0 & 2.0 | 고운 시트론 가루 | 2.0 | 2.0 | 1.0 | 0.5 | 30.0 | 50.0 |  |
| 무릉 | 장비 부품 합성기(무릉) | 정련된 오리고 크러스트 & 식양 | 10.0 & 10.0 | 식양 장비 부품 | 5.0 | 10.0 | 1.0 | 0.1 | 6.0 | 10.0 |  |
| 무릉 | 장비 부품 합성기(무릉) | 적동 부품 & 식양 | 10.0 & 10.0 | 적동 장비 부품 | 5.0 | 10.0 | 1.0 | 0.1 | 6.0 | 10.0 |  |
| 무릉 | 장비 부품 합성기(무릉) | 혁동 부품 & 중식양 | 2.0 & 2.0 | 혁동 장비 부품 | 9.0 | 10.0 | 1.0 | 0.1 | 6.0 | 10.0 |  |
| 무릉 | 장비 부품 합성기(무릉) | 작동 부품 & 중식양 | 1.0 & 2.0 | 작동 장비 부품 | 9.0 | 10.0 | 1.0 | 0.1 | 6.0 | 10.0 |  |
| 무릉 | 충진기(액체) | 청정수 & 자수정 병 | 1.0 & 1.0 | 자수정 병(청정수 담기 완료) | 3.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 청정수 & 페리움 병 | 1.0 & 1.0 | 페리움 병(청정수 담기 완료) | 3.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 청정수 & 강철 병 | 1.0 & 1.0 | 강철 병(청정수 담기 완료) | 6.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 청정수 & 크리스톤 병 | 1.0 & 1.0 | 크리스톤 병(청정수 담기 완료) | 6.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 청정수 & 적동 병 | 1.0 & 1.0 | 적동 병(청정수 담기 완료) | 3.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 청정수 & 혁동 병 | 1.0 & 1.0 | 혁동 병(청정수 담기 완료) | 7.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 야침 용액 & 자수정 병 | 1.0 & 1.0 | 자수정 병(야침 용액 담기 완료) | 3.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 야침 용액 & 페리움 병 | 1.0 & 1.0 | 페리움 병(야침 용액 담기 완료) | 3.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 야침 용액 & 강철 병 | 1.0 & 1.0 | 강철 병(야침 용액 담기 완료) | 6.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 야침 용액 & 크리스톤 병 | 1.0 & 1.0 | 크리스톤 병(야침 용액 담기 완료) | 6.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 야침 용액 & 적동 병 | 1.0 & 1.0 | 적동 병(야침 용액 담기 완료) | 3.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 야침 용액 & 혁동 병 | 1.0 & 1.0 | 혁동 병(야침 용액 담기 완료) | 7.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 금초 용액 & 자수정 병 | 1.0 & 1.0 | 자수정 병(금초 용액 담기 완료) | 3.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 금초 용액 & 페리움 병 | 1.0 & 1.0 | 페리움 병(금초 용액 담기 완료) | 3.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 금초 용액 & 강철 병 | 1.0 & 1.0 | 강철 병(금초 용액 담기 완료) | 6.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 금초 용액 & 크리스톤 병 | 1.0 & 1.0 | 크리스톤 병(금초 용액 담기 완료) | 6.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 금초 용액 & 적동 병 | 1.0 & 1.0 | 적동 병(금초 용액 담기 완료) | 3.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 금초 용액 & 혁동 병 | 1.0 & 1.0 | 혁동 병(금초 용액 담기 완료) | 7.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 액화 식양 & 자수정 병 | 1.0 & 1.0 | 자수정 병(액화 식양 담기 완료) | 7.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 액화 식양 & 페리움 병 | 1.0 & 1.0 | 페리움 병(액화 식양 담기 완료) | 7.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 액화 식양 & 강철 병 | 1.0 & 1.0 | 강철 병(액화 식양 담기 완료) | 7.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 액화 식양 & 크리스톤 병 | 1.0 & 1.0 | 크리스톤 병(액화 식양 담기 완료) | 7.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 액화 식양 & 적동 병 | 1.0 & 1.0 | 적동 병(액화 식양 담기 완료) | 7.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 액화 식양 & 혁동 병 | 1.0 & 1.0 | 혁동 병(액화 식양 담기 완료) | 7.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 오염수 & 자수정 병 | 1.0 & 1.0 | 자수정 병(오염수 담기 완료) | 3.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 오염수 & 페리움 병 | 1.0 & 1.0 | 페리움 병(오염수 담기 완료) | 3.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 오염수 & 강철 병 | 1.0 & 1.0 | 강철 병(오염수 담기 완료) | 6.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 오염수 & 크리스톤 병 | 1.0 & 1.0 | 크리스톤 병(오염수 담기 완료) | 6.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 오염수 & 적동 병 | 1.0 & 1.0 | 적동 병(오염수 담기 완료) | 3.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 오염수 & 혁동 병 | 1.0 & 1.0 | 혁동 병(오염수 담기 완료) | 7.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 양정 폐액 & 자수정 병 | 1.0 & 1.0 | 자수정 병(양정 폐액 담기 완료) | 8.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 양정 폐액 & 페리움 병 | 1.0 & 1.0 | 페리움 병(양정 폐액 담기 완료) | 8.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 양정 폐액 & 강철 병 | 1.0 & 1.0 | 강철 병(양정 폐액 담기 완료) | 8.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 양정 폐액 & 크리스톤 병 | 1.0 & 1.0 | 크리스톤 병(양정 폐액 담기 완료) | 8.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 양정 폐액 & 적동 병 | 1.0 & 1.0 | 적동 병(양정 폐액 담기 완료) | 8.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 양정 폐액 & 혁동 병 | 1.0 & 1.0 | 혁동 병(양정 폐액 담기 완료) | 8.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 불활성 양정 폐액 & 자수정 병 | 1.0 & 1.0 | 자수정 병(불활성 양정 폐액 담기 완료) | 8.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 불활성 양정 폐액 & 페리움 병 | 1.0 & 1.0 | 페리움 병(불활성 양정 폐액 담기 완료) | 8.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 불활성 양정 폐액 & 강철 병 | 1.0 & 1.0 | 강철 병(불활성 양정 폐액 담기 완료) | 8.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 불활성 양정 폐액 & 크리스톤 병 | 1.0 & 1.0 | 크리스톤 병(불활성 양정 폐액 담기 완료) | 8.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 불활성 양정 폐액 & 적동 병 | 1.0 & 1.0 | 적동 병(불활성 양정 폐액 담기 완료) | 8.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 불활성 양정 폐액 & 혁동 병 | 1.0 & 1.0 | 혁동 병(불활성 양정 폐액 담기 완료) | 8.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 액화 중식양 & 자수정 병 | 1.0 & 1.0 | 자수정 병(액화 중식양 담기 완료) | 10.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 액화 중식양 & 페리움 병 | 1.0 & 1.0 | 페리움 병(액화 중식양 담기 완료) | 10.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 액화 중식양 & 강철 병 | 1.0 & 1.0 | 강철 병(액화 중식양 담기 완료) | 10.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 액화 중식양 & 크리스톤 병 | 1.0 & 1.0 | 크리스톤 병(액화 중식양 담기 완료) | 10.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 액화 중식양 & 적동 병 | 1.0 & 1.0 | 적동 병(액화 중식양 담기 완료) | 10.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 액화 중식양 & 혁동 병 | 1.0 & 1.0 | 혁동 병(액화 중식양 담기 완료) | 10.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 산성 침적물 & 자수정 병 | 1.0 & 1.0 | 자수정 병(산성 침적물 담기 완료) | 3.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 산성 침적물 & 페리움 병 | 1.0 & 1.0 | 페리움 병(산성 침적물 담기 완료) | 3.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 산성 침적물 & 강철 병 | 1.0 & 1.0 | 강철 병(산성 침적물 담기 완료) | 6.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 산성 침적물 & 크리스톤 병 | 1.0 & 1.0 | 크리스톤 병(산성 침적물 담기 완료) | 6.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 산성 침적물 & 적동 병 | 1.0 & 1.0 | 적동 병(산성 침적물 담기 완료) | 3.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 산성 침적물 & 혁동 병 | 1.0 & 1.0 | 혁동 병(산성 침적물 담기 완료) | 7.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 적동 용액 & 자수정 병 | 1.0 & 1.0 | 자수정 병(적동 용액 담기 완료) | 4.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 적동 용액 & 페리움 병 | 1.0 & 1.0 | 페리움 병(적동 용액 담기 완료) | 4.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 적동 용액 & 강철 병 | 1.0 & 1.0 | 강철 병(적동 용액 담기 완료) | 6.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 적동 용액 & 크리스톤 병 | 1.0 & 1.0 | 크리스톤 병(적동 용액 담기 완료) | 6.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 적동 용액 & 적동 병 | 1.0 & 1.0 | 적동 병(적동 용액 담기 완료) | 4.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 적동 용액 & 혁동 병 | 1.0 & 1.0 | 혁동 병(적동 용액 담기 완료) | 7.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 혁동 용액 & 자수정 병 | 1.0 & 1.0 | 자수정 병(혁동 용액 담기 완료) | 5.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 혁동 용액 & 페리움 병 | 1.0 & 1.0 | 페리움 병(혁동 용액 담기 완료) | 5.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 혁동 용액 & 강철 병 | 1.0 & 1.0 | 강철 병(혁동 용액 담기 완료) | 6.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 혁동 용액 & 크리스톤 병 | 1.0 & 1.0 | 크리스톤 병(혁동 용액 담기 완료) | 6.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 혁동 용액 & 적동 병 | 1.0 & 1.0 | 적동 병(혁동 용액 담기 완료) | 5.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(액체) | 혁동 용액 & 혁동 병 | 1.0 & 1.0 | 혁동 병(혁동 용액 담기 완료) | 7.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(기체) | 수증기 & 적동 내압 캔 | 1.0 & 1.0 | 적동 내압 캔(수증기 담기 완료) | 9.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(기체) | 산성 기체 & 적동 내압 캔 | 1.0 & 1.0 | 적동 내압 캔(산성 기체 담기 완료) | 9.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(기체) | 식양 기체 & 적동 내압 캔 | 1.0 & 1.0 | 적동 내압 캔(식양 기체 담기 완료) | 9.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(기체) | 중식양 기체 & 적동 내압 캔 | 1.0 & 1.0 | 적동 내압 캔(중식양 기체 담기 완료) | 9.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(기체) | 비활성 기체 & 적동 내압 캔 | 1.0 & 1.0 | 적동 내압 캔(비활성 기체 담기 완료) | 9.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(기체) | 적동 기체 & 적동 내압 캔 | 1.0 & 1.0 | 적동 내압 캔(적동 기체 담기 완료) | 9.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(기체) | 혁동 기체 & 적동 내압 캔 | 1.0 & 1.0 | 적동 내압 캔(혁동 기체 담기 완료) | 9.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(기체) | 작동 기체 & 적동 내압 캔 | 1.0 & 1.0 | 적동 내압 캔(작동 기체 담기 완료) | 9.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 |  |
| 무릉 | 충진기(기체) | 맑은 기체 휘동 & 적동 내압 캔 | 1.0 & 1.0 | 적동 내압 캔(맑은 기체 휘동 담기 완료) | 9.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 | endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 무릉 | 충진기(기체) | 탁한 기체 휘동 & 적동 내압 캔 | 1.0 & 1.0 | 적동 내압 캔(탁한 기체 휘동 담기 완료) | 9.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 | endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 무릉 | 충진기(기체) | 기체 형동 & 적동 내압 캔 | 1.0 & 1.0 | 적동 내압 캔(기체 형동 담기 완료) | 9.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 | endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 무릉 | 충진기(기체) | 기체 형식양 & 적동 내압 캔 | 1.0 & 1.0 | 적동 내압 캔(기체 형식양 담기 완료) | 9.0 | 2.0 | 1.0 | 0.5 | 30.0 | 20.0 | endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 무릉 | 포장기(무릉) | 페리움 부품 & 페리움 병(야침 용액 담기 완료) | 10.0 & 5.0 | 야침 주사약 | 4.0 | 10.0 | 1.0 | 0.1 | 6.0 | 20.0 |  |
| 무릉 | 포장기(무릉) | 페리움 부품 & 페리움 병(금초 용액 담기 완료) | 10.0 & 5.0 | 금초 청량음료 | 4.0 | 10.0 | 1.0 | 0.1 | 6.0 | 20.0 |  |
| 무릉 | 포장기(무릉) | 적동 부품 & 적동 병(야침 용액 담기 완료) | 10.0 & 5.0 | 고급 야침 주사약 | 4.0 | 10.0 | 1.0 | 0.1 | 6.0 | 20.0 |  |
| 무릉 | 포장기(무릉) | 적동 부품 & 적동 병(금초 용액 담기 완료) | 10.0 & 5.0 | 고급 금초 청량음료 | 4.0 | 10.0 | 1.0 | 0.1 | 6.0 | 20.0 |  |
| 무릉 | 포장기(무릉) | 식양 & 고운 오리지늄 가루 | 5.0 & 15.0 | 저용량 무릉 배터리 | 6.0 | 10.0 | 1.0 | 0.1 | 6.0 | 20.0 | 전력발전량: 1600 |
| 무릉 | 포장기(무릉) | 양정 & 고운 오리지늄 가루 | 5.0 & 20 | 중용량 무릉 배터리 | 6.0 | 10.0 | 1.0 | 0.1 | 6.0 | 20.0 | 전력발전량: 3200 |
| 무릉 | 포장기(무릉) | 적동 내압 캔 & 식양 | 1.0 & 1.0 | 분리 필터 | 9.0 | 2.0 | 2.0 | 1.0 | 60.0 | 20.0 |  |
| 무릉 | 포장기(무릉) | 명형 적동 부품 & 명형 식양 | 10.0 & 5.0 | 적동 명양 부품 | 11.0 | 10.0 | 5.0 | 0.5 | 30.0 | 20.0 | 설비 1대당 입력: 명형 적동 부품 60 PPM & 명형 식양 30 PPM. 명형 적동 부품 60 PPM = 부품 가공기(무릉) 2대 = 명형 적동 60 PPM(벨트 2줄). 명형 식양은 명 환경 변환품. |
| 무릉 | 포장기(무릉) | 회형 적동 부품 & 중식양 | 15.0 & 2.0 | 적동 중장갑 부품 | 11.0 | 10.0 | 5.0 | 0.5 | 30.0 | 20.0 | 설비 1대당 입력: 회형 적동 부품 90 PPM & 중식양 12 PPM. 회형 적동 부품 90 PPM = 부품 가공기(무릉) 3대 = 회형 적동 90 PPM(벨트 3줄). 중식양은 천화로 또는 균형로에서 생산. |
| 무릉 | 균형로 | 명형 식양 & 회형 식양 | 5.0 & 5.0 | 중식양 | 10.0 | 10.0 | 2.0 | 0.2 | 12.0 | 50.0 | 명회로·고체/기체 전환기와 같은 티어의 설비. 설비 1대당 입력: 명형 식양 30 PPM & 회형 식양 30 PPM(벨트 각 1줄). |
| 무릉 | 균형로 | 명형 적동 & 회형 적동 | 10.0 & 10.0 | 혁동 조각 | 10.0 | 10.0 | 5.0 | 0.5 | 30.0 | 50.0 | 명회로·고체/기체 전환기와 같은 티어의 설비. 설비 1대당 입력: 명형 적동 60 PPM & 회형 적동 60 PPM(벨트 각 2줄). |
| 무릉 | 균형로 | 형식양 & 형동 | 10.0 & 10.0 | 휘동 | 10.0 | 10.0 | 5.0 | 0.5 | 30.0 | 50.0 | 설비 1대당 입력: 형식양 60 PPM & 형동 60 PPM(벨트 각 2줄). 휘동 1개당 형식양·형동 각 2개로, 기체 경로(각 1개)보다 재료 효율이 절반. 분리 필터 불필요. |
| 무릉 | 포장기(무릉) | 휘동 부품 & 고운 오리지늄 가루 | 5.0 & 5.0 | 휘동 에너지 블록 | 14.0 | 10.0 | 5.0 | 0.5 | 30.0 | 20.0 | 설비 1대당 입력: 휘동 부품 30 PPM & 고운 오리지늄 가루 30 PPM. |
| 무릉 | 포장기(무릉) | 형식양 & 고운 오리지늄 가루 | 5.0 & 20.0 | 고용량 무릉 배터리 | 10.0 | 10.0 | 1.0 | 0.1 | 6.0 | 20.0 | 전력발전량: 6400 (열에너지 뱅크 40초). 설비 1대당 입력: 형식양 30 PPM & 고운 오리지늄 가루 120 PPM. |
| 무릉 | 반응기 | 청정수 & 금초 가루 | 1.0 & 1.0 | 금초 용액 | 2.0 | 2.0 | 1.0 | 0.5 | 30.0 | 50.0 | 반응기 슬롯 5개 중 3개 사용 |
| 무릉 | 반응기 | 청정수 & 야침 가루 | 1.0 & 1.0 | 야침 용액 | 2.0 | 2.0 | 1.0 | 0.5 | 30.0 | 50.0 | 반응기 슬롯 5개 중 3개 사용 |
| 무릉 | 반응기 | 청정수 & 식양 | 1.0 & 1.0 | 액화 식양 | 6.0 | 2.0 | 1.0 | 0.5 | 30.0 | 50.0 | 반응기 슬롯 5개 중 3개 사용 |
| 무릉 | 반응기 | 액화 식양 & 오염수 | 1.0 & 1.0 | 양정 폐액 & 불활성 양정 폐액 | 7.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 50.0 | 반응기 슬롯 5개 중 4개 사용 |
| 무릉 | 반응기 | 양정 폐액 & 페리움 가루 | 2.0 & 1.0 | 양정 & 오염수 | 8.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 50.0 | 반응기 슬롯 5개 중 4개 사용 |
| 무릉 | 반응기 | 혁동 용액 & 페리움 가루 | 2.0 & 1.0 | 혁동 조각 & 오염수 | 5.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 50.0 | 반응기 슬롯 5개 중 4개 사용 |
| 무릉 | 반응기 | 중식양 & 산성 침적물 | 1.0 & 1.0 | 액화 중식양 | 9.0 | 2.0 | 1.0 | 0.5 | 30.0 | 50.0 | 반응기 슬롯 5개 중 3개 사용 |
| 무릉 | 반응기 | 적동 가루 & 산성 침적물 | 1.0 & 1.0 | 적동 용액 | 3.0 | 2.0 | 1.0 | 0.5 | 30.0 | 50.0 | 반응기 슬롯 5개 중 3개 사용 |
| 무릉 | 반응기 | 청정수 & 유채꽃 | 1.0 & 1.0 | 유채기름 | 2.0 | 2.0 | 1.0 | 0.5 | 30.0 | 50.0 | 반응기 슬롯 5개 중 3개 사용. endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 무릉 | 반응기 | 청정수 & 납작 감자 잎 가루 | 1.0 & 1.0 | 포만 사료 | 2.0 | 2.0 | 1.0 | 0.5 | 30.0 | 50.0 | 반응기 슬롯 5개 중 3개 사용. endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 무릉 | 반응기 | 청정수 & 둥근 콩 껍질 가루 | 1.0 & 1.0 | 복합 포만 사료 | 2.0 | 2.0 | 1.0 | 0.5 | 30.0 | 50.0 | 반응기 슬롯 5개 중 3개 사용. endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 무릉 | 천화로 | 청정수 & 안정된 카본 조각 | 1.0 & 2.0 | 식양 | 5.0 | 2.0 | 1.0 | 0.5 | 30.0 | 50.0 | 천화로 최대 16개 설치 가능 (게임 버전 1.7 기준, 모든 천화로 레시피 합산) |
| 무릉 | 천화로 | 청정수 & 카본 조각 | 1.0 & 1.0 | 식양 | 9.0 | 2.0 | 1.0 | 0.5 | 30.0 | 50.0 | 기체 분산기를 활용한 안정 환경 내에서만 |
| 무릉 | 천화로 | 액화 식양 & 버든비스트의 배설물 | 1.0 & 1.0 | 팽지박 | 7.0 | 2.0 | 1.0 | 0.5 | 30.0 | 50.0 | 배설물은 채집으로만 획득가능 |
| 무릉 | 천화로 | 식양 & 양정 폐액 | 10.0 & 5.0 | 중식양 | 8.0 | 10.0 | 1.0 | 0.1 | 6.0 | 50.0 |  |
| 무릉 | 분해기 | 자수정 병(청정수 담기 완료) | 1.0 | 청정수 & 자수정 병 | 4.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 페리움 병(청정수 담기 완료) | 1.0 | 청정수 & 페리움 병 | 4.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 강철 병(청정수 담기 완료) | 1.0 | 청정수 & 강철 병 | 7.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 크리스톤 병(청정수 담기 완료) | 1.0 | 청정수 & 크리스톤 병 | 7.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 적동 병(청정수 담기 완료) | 1.0 | 청정수 & 적동 병 | 4.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 혁동 병(청정수 담기 완료) | 1.0 | 청정수 & 혁동 병 | 8.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 자수정 병(금초 용액 담기 완료) | 1.0 | 금초 용액 & 자수정 병 | 4.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 페리움 병(금초 용액 담기 완료) | 1.0 | 금초 용액 & 페리움 병 | 4.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 강철 병(금초 용액 담기 완료) | 1.0 | 금초 용액 & 강철 병 | 7.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 크리스톤 병(금초 용액 담기 완료) | 1.0 | 금초 용액 & 크리스톤 병 | 7.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 적동 병(금초 용액 담기 완료) | 1.0 | 금초 용액 & 적동 병 | 4.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 혁동 병(금초 용액 담기 완료) | 1.0 | 금초 용액 & 혁동 병 | 8.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 자수정 병(야침 용액 담기 완료) | 1.0 | 야침 용액 & 자수정 병 | 4.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 페리움 병(야침 용액 담기 완료) | 1.0 | 야침 용액 & 페리움 병 | 4.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 강철 병(야침 용액 담기 완료) | 1.0 | 야침 용액 & 강철 병 | 7.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 크리스톤 병(야침 용액 담기 완료) | 1.0 | 야침 용액 & 크리스톤 병 | 7.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 적동 병(야침 용액 담기 완료) | 1.0 | 야침 용액 & 적동 병 | 4.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 혁동 병(야침 용액 담기 완료) | 1.0 | 야침 용액 & 혁동 병 | 8.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 자수정 병(액화 식양 담기 완료) | 1.0 | 액화 식양 & 자수정 병 | 8.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 페리움 병(액화 식양 담기 완료) | 1.0 | 액화 식양 & 페리움 병 | 8.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 강철 병(액화 식양 담기 완료) | 1.0 | 액화 식양 & 강철 병 | 8.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 크리스톤 병(액화 식양 담기 완료) | 1.0 | 액화 식양 & 크리스톤 병 | 8.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 적동 병(액화 식양 담기 완료) | 1.0 | 액화 식양 & 적동 병 | 8.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 혁동 병(액화 식양 담기 완료) | 1.0 | 액화 식양 & 혁동 병 | 8.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 자수정 병(오염수 담기 완료) | 1.0 | 오염수 & 자수정 병 | 4.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 페리움 병(오염수 담기 완료) | 1.0 | 오염수 & 페리움 병 | 4.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 강철 병(오염수 담기 완료) | 1.0 | 오염수 & 강철 병 | 7.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 크리스톤 병(오염수 담기 완료) | 1.0 | 오염수 & 크리스톤 병 | 7.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 적동 병(오염수 담기 완료) | 1.0 | 오염수 & 적동 병 | 4.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 혁동 병(오염수 담기 완료) | 1.0 | 오염수 & 혁동 병 | 8.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 자수정 병(양정 폐액 담기 완료) | 1.0 | 양정 폐액 & 자수정 병 | 9.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 페리움 병(양정 폐액 담기 완료) | 1.0 | 양정 폐액 & 페리움 병 | 9.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 강철 병(양정 폐액 담기 완료) | 1.0 | 양정 폐액 & 강철 병 | 9.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 크리스톤 병(양정 폐액 담기 완료) | 1.0 | 양정 폐액 & 크리스톤 병 | 9.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 적동 병(양정 폐액 담기 완료) | 1.0 | 양정 폐액 & 적동 병 | 9.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 혁동 병(양정 폐액 담기 완료) | 1.0 | 양정 폐액 & 혁동 병 | 9.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 자수정 병(불활성 양정 폐액 담기 완료) | 1.0 | 불활성 양정 폐액 & 자수정 병 | 9.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 페리움 병(불활성 양정 폐액 담기 완료) | 1.0 | 불활성 양정 폐액 & 페리움 병 | 9.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 강철 병(불활성 양정 폐액 담기 완료) | 1.0 | 불활성 양정 폐액 & 강철 병 | 9.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 크리스톤 병(불활성 양정 폐액 담기 완료) | 1.0 | 불활성 양정 폐액 & 크리스톤 병 | 9.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 적동 병(불활성 양정 폐액 담기 완료) | 1.0 | 불활성 양정 폐액 & 적동 병 | 9.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 혁동 병(불활성 양정 폐액 담기 완료) | 1.0 | 불활성 양정 폐액 & 혁동 병 | 9.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 자수정 병(액화 중식양 담기 완료) | 1.0 | 액화 중식양 & 자수정 병 | 9.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 페리움 병(액화 중식양 담기 완료) | 1.0 | 액화 중식양 & 페리움 병 | 9.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 강철 병(액화 중식양 담기 완료) | 1.0 | 액화 중식양 & 강철 병 | 9.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 크리스톤 병(액화 중식양 담기 완료) | 1.0 | 액화 중식양 & 크리스톤 병 | 9.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 적동 병(액화 중식양 담기 완료) | 1.0 | 액화 중식양 & 적동 병 | 9.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 혁동 병(액화 중식양 담기 완료) | 1.0 | 액화 중식양 & 혁동 병 | 9.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 자수정 병(산성 침적물 담기 완료) | 1.0 | 산성 침적물 & 자수정 병 | 4.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 페리움 병(산성 침적물 담기 완료) | 1.0 | 산성 침적물 & 페리움 병 | 4.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 강철 병(산성 침적물 담기 완료) | 1.0 | 산성 침적물 & 강철 병 | 7.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 크리스톤 병(산성 침적물 담기 완료) | 1.0 | 산성 침적물 & 크리스톤 병 | 7.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 적동 병(산성 침적물 담기 완료) | 1.0 | 산성 침적물 & 적동 병 | 4.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 혁동 병(산성 침적물 담기 완료) | 1.0 | 산성 침적물 & 혁동 병 | 8.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 자수정 병(적동 용액 담기 완료) | 1.0 | 적동 용액 & 자수정 병 | 5.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 페리움 병(적동 용액 담기 완료) | 1.0 | 적동 용액 & 페리움 병 | 5.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 강철 병(적동 용액 담기 완료) | 1.0 | 적동 용액 & 강철 병 | 7.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 크리스톤 병(적동 용액 담기 완료) | 1.0 | 적동 용액 & 크리스톤 병 | 7.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 적동 병(적동 용액 담기 완료) | 1.0 | 적동 용액 & 적동 병 | 5.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 혁동 병(적동 용액 담기 완료) | 1.0 | 적동 용액 & 혁동 병 | 8.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 자수정 병(혁동 용액 담기 완료) | 1.0 | 혁동 용액 & 자수정 병 | 6.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 페리움 병(혁동 용액 담기 완료) | 1.0 | 혁동 용액 & 페리움 병 | 6.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 강철 병(혁동 용액 담기 완료) | 1.0 | 혁동 용액 & 강철 병 | 7.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 크리스톤 병(혁동 용액 담기 완료) | 1.0 | 혁동 용액 & 크리스톤 병 | 7.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 적동 병(혁동 용액 담기 완료) | 1.0 | 혁동 용액 & 적동 병 | 6.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 혁동 병(혁동 용액 담기 완료) | 1.0 | 혁동 용액 & 혁동 병 | 8.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 적동 내압 캔(수증기 담기 완료) | 1.0 | 수증기 & 적동 내압 캔 | 9.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 적동 내압 캔(산성 기체 담기 완료) | 1.0 | 산성 기체 & 적동 내압 캔 | 9.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 적동 내압 캔(식양 기체 담기 완료) | 1.0 | 식양 기체 & 적동 내압 캔 | 9.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 적동 내압 캔(중식양 기체 담기 완료) | 1.0 | 중식양 기체 & 적동 내압 캔 | 9.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 적동 내압 캔(비활성 기체 담기 완료) | 1.0 | 비활성 기체 & 적동 내압 캔 | 9.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 적동 내압 캔(적동 기체 담기 완료) | 1.0 | 적동 기체 & 적동 내압 캔 | 9.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 적동 내압 캔(혁동 기체 담기 완료) | 1.0 | 혁동 기체 & 적동 내압 캔 | 9.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 적동 내압 캔(작동 기체 담기 완료) | 1.0 | 작동 기체 & 적동 내압 캔 | 9.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 |  |
| 무릉 | 분해기 | 적동 내압 캔(맑은 기체 휘동 담기 완료) | 1.0 | 맑은 기체 휘동 & 적동 내압 캔 | 9.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 | endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 무릉 | 분해기 | 적동 내압 캔(탁한 기체 휘동 담기 완료) | 1.0 | 탁한 기체 휘동 & 적동 내압 캔 | 9.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 | endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 무릉 | 분해기 | 적동 내압 캔(기체 형동 담기 완료) | 1.0 | 기체 형동 & 적동 내압 캔 | 9.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 | endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 무릉 | 분해기 | 적동 내압 캔(기체 형식양 담기 완료) | 1.0 | 기체 형식양 & 적동 내압 캔 | 9.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 20.0 | endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 무릉 | 정제기 | 불활성 양정 폐액 | 4.0 | 양정 폐액 & 청정수 | 8.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 50.0 |  |
| 무릉 | 정제기 | 적동 용액 | 4.0 | 혁동 용액 & 산성 침적물 | 4.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 50.0 |  |
| 무릉 | 정제기 | 식양 기체 & 분리 필터 | 2.0 & 2.0 | 중식양 기체 | 10.0 | 2.0 | 1.0 | 0.5 | 30.0 | 50.0 | 안정 환경 내에서는 분리 필터 사용량 반감 |
| 무릉 | 정제기 | 적동 기체 & 분리 필터 | 2.0 & 2.0 | 혁동 기체 | 10.0 | 2.0 | 2.0 | 1.0 | 60.0 | 50.0 | 안정 환경 내에서는 분리 필터 사용량 반감 |
| 무릉 | 정제기 | 탁한 기체 휘동 & 분리 필터 | 2.0 & 2.0 | 맑은 기체 휘동 | 11.0 | 2.0 | 2.0 | 1.0 | 60.0 | 50.0 | 설비 1대당 입력: 탁한 기체 휘동 60 PPM & 분리 필터 60 PPM. 안정 환경에서도 분리 필터 반감 없음. |
| 무릉 | 확장 반응기 | 청정수 & 금초 가루 | 1.0 & 1.0 | 금초 용액 | 2.0 | 2.0 | 1.0 | 0.5 | 30.0 | 100.0 | 반응기와 공정 같은데 캐시 구역이 많아서 최대 8슬롯까지 사용 가능(e.g. 청정수&식양&오염수&페리움가루 -> 양정 확장 반응기 1개로 생산가능) |
| 무릉 | 확장 반응기 | 청정수 & 야침 가루 | 1.0 & 1.0 | 야침 용액 | 2.0 | 2.0 | 1.0 | 0.5 | 30.0 | 100.0 | 반응기와 공정 같은데 캐시 구역이 많아서 최대 8슬롯까지 사용 가능(e.g. 청정수&식양&오염수&페리움가루 -> 양정 확장 반응기 1개로 생산가능) |
| 무릉 | 확장 반응기 | 청정수 & 식양 | 1.0 & 1.0 | 액화 식양 | 6.0 | 2.0 | 1.0 | 0.5 | 30.0 | 100.0 | 반응기와 공정 같은데 캐시 구역이 많아서 최대 8슬롯까지 사용 가능(e.g. 청정수&식양&오염수&페리움가루 -> 양정 확장 반응기 1개로 생산가능) |
| 무릉 | 확장 반응기 | 액화 식양 & 오염수 | 1.0 & 1.0 | 양정 폐액 & 불활성 양정 폐액 | 7.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 100.0 | 반응기와 공정 같은데 캐시 구역이 많아서 최대 8슬롯까지 사용 가능(e.g. 청정수&식양&오염수&페리움가루 -> 양정 확장 반응기 1개로 생산가능) |
| 무릉 | 확장 반응기 | 양정 폐액 & 페리움 가루 | 2.0 & 1.0 | 양정 & 오염수 | 8.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 100.0 | 반응기와 공정 같은데 캐시 구역이 많아서 최대 8슬롯까지 사용 가능(e.g. 청정수&식양&오염수&페리움가루 -> 양정 확장 반응기 1개로 생산가능) |
| 무릉 | 확장 반응기 | 혁동 용액 & 페리움 가루 | 2.0 & 1.0 | 혁동 조각 & 오염수 | 5.0 | 2.0 | 1.0 & 1.0 | 0.5 & 0.5 | 30.0 & 30.0 | 100.0 | 반응기와 공정 같은데 캐시 구역이 많아서 최대 8슬롯까지 사용 가능(e.g. 청정수&식양&오염수&페리움가루 -> 양정 확장 반응기 1개로 생산가능) |
| 무릉 | 확장 반응기 | 중식양 & 산성 침적물 | 1.0 & 1.0 | 액화 중식양 | 9.0 | 2.0 | 1.0 | 0.5 | 30.0 | 100.0 | 반응기와 공정 같은데 캐시 구역이 많아서 최대 8슬롯까지 사용 가능(e.g. 청정수&식양&오염수&페리움가루 -> 양정 확장 반응기 1개로 생산가능) |
| 무릉 | 확장 반응기 | 적동 가루 & 산성 침적물 | 1.0 & 1.0 | 적동 용액 | 3.0 | 2.0 | 1.0 | 0.5 | 30.0 | 100.0 | 반응기와 공정 같은데 캐시 구역이 많아서 최대 8슬롯까지 사용 가능(e.g. 청정수&식양&오염수&페리움가루 -> 양정 확장 반응기 1개로 생산가능) |
| 무릉 | 확장 반응기 | 청정수 & 유채꽃 | 1.0 & 1.0 | 유채기름 | 2.0 | 2.0 | 1.0 | 0.5 | 30.0 | 100.0 | 반응기와 공정 같은데 캐시 구역이 많아서 최대 8슬롯까지 사용 가능(e.g. 청정수&식양&오염수&페리움가루 -> 양정 확장 반응기 1개로 생산가능) endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 무릉 | 확장 반응기 | 청정수 & 납작 감자 잎 가루 | 1.0 & 1.0 | 포만 사료 | 2.0 | 2.0 | 1.0 | 0.5 | 30.0 | 100.0 | 반응기와 공정 같은데 캐시 구역이 많아서 최대 8슬롯까지 사용 가능(e.g. 청정수&식양&오염수&페리움가루 -> 양정 확장 반응기 1개로 생산가능) endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 무릉 | 확장 반응기 | 청정수 & 둥근 콩 껍질 가루 | 1.0 & 1.0 | 복합 포만 사료 | 2.0 | 2.0 | 1.0 | 0.5 | 30.0 | 100.0 | 반응기와 공정 같은데 캐시 구역이 많아서 최대 8슬롯까지 사용 가능(e.g. 청정수&식양&오염수&페리움가루 -> 양정 확장 반응기 1개로 생산가능) endfield-calc 1.7 대조로 추가(재희 님 확인 2026-12-18) |
| 무릉 | 액체-기체 전환기 | 청정수 | 1.0 | 수증기 | 8.0 | 2.0 | 1.0 | 0.5 | 30.0 | 50.0 | 입력-출력 반대도 가능, 시간은 동일, 기계 동작에 액화 식양 6PPM을 소모함 |
| 무릉 | 액체-기체 전환기 | 산성 침적물 | 1.0 | 산성 기체 | 8.0 | 2.0 | 1.0 | 0.5 | 30.0 | 50.0 | 입력-출력 반대도 가능, 시간은 동일, 기계 동작에 액화 식양 6PPM을 소모함 |
| 무릉 | 액체-기체 전환기 | 액화 식양 | 1.0 | 식양 기체 | 8.0 | 2.0 | 1.0 | 0.5 | 30.0 | 50.0 | 입력-출력 반대도 가능, 시간은 동일, 기계 동작에 액화 식양 6PPM을 소모함 |
| 무릉 | 액체-기체 전환기 | 액화 중식양 | 2.0 | 중식양 기체 | 8.0 | 10.0 | 5.0 | 0.5 | 30.0 | 50.0 | 입력-출력 반대도 가능, 시간은 동일, 기계 동작에 액화 식양 6PPM을 소모함 |
| 무릉 | 액체-기체 전환기 | 적동 용액 | 2.0 | 적동 기체 | 8.0 | 2.0 | 1.0 | 0.5 | 30.0 | 50.0 | 입력-출력 반대도 가능, 시간은 동일, 기계 동작에 액화 식양 6PPM을 소모함 |
| 무릉 | 액체-기체 전환기 | 혁동 용액 | 1.0 | 혁동 기체 | 8.0 | 2.0 | 1.0 | 0.5 | 30.0 | 50.0 | 입력-출력 반대도 가능, 시간은 동일, 기계 동작에 액화 식양 6PPM을 소모함 |
| 무릉 | 고체-기체 전환기 | 식양 | 1.0 | 식양 기체 | 8.0 | 2.0 | 1.0 | 0.5 | 30.0 | 50.0 | 입력-출력 반대도 가능, 시간은 동일, 기계 동작에 식양 기체 6PPM을 소모함 |
| 무릉 | 고체-기체 전환기 | 중식양 | 2.0 | 중식양 기체 | 8.0 | 10.0 | 5.0 | 0.5 | 30.0 | 50.0 | 입력-출력 반대도 가능, 시간은 동일, 기계 동작에 식양 기체 6PPM을 소모함 |
| 무릉 | 고체-기체 전환기 | 적동 조각 | 2.0 | 적동 기체 | 8.0 | 2.0 | 1.0 | 0.5 | 30.0 | 50.0 | 입력-출력 반대도 가능, 시간은 동일, 기계 동작에 식양 기체 6PPM을 소모함 |
| 무릉 | 고체-기체 전환기 | 혁동 조각 | 1.0 | 혁동 기체 | 8.0 | 2.0 | 2.0 | 1.0 | 60.0 | 50.0 | 입력-출력 반대도 가능, 시간은 동일, 기계 동작에 식양 기체 6PPM을 소모함 |
| 무릉 | 고체-기체 전환기 | 작동 조각 | 1.0 | 작동 기체 | 9.0 | 2.0 | 1.0 | 0.5 | 30.0 | 50.0 | 입력-출력 반대도 가능, 시간은 동일, 기계 동작에 식양 기체 6PPM을 소모함 |
| 무릉 | 고체-기체 전환기 | 형식양 | 2.0 | 기체 형식양 | 10.0 | 2.0 | 1.0 | 0.5 | 30.0 | 50.0 | 고체 2 : 기체 1. 설비 1대당 입력 형식양 60 PPM. 기계 동작에 식양 기체 6PPM을 소모함. |
| 무릉 | 고체-기체 전환기 | 형동 | 2.0 | 기체 형동 | 10.0 | 2.0 | 1.0 | 0.5 | 30.0 | 50.0 | 고체 2 : 기체 1. 설비 1대당 입력 형동 60 PPM. 기계 동작에 식양 기체 6PPM을 소모함. |
| 무릉 | 고체-기체 전환기 | 맑은 기체 휘동 | 2.0 | 휘동 | 12.0 | 2.0 | 2.0 | 1.0 | 60.0 | 50.0 | 기체 → 고체 방향. 기체 2 : 고체 2. 설비 1대당 입력 맑은 기체 휘동 60 PPM. 기계 동작에 식양 기체 6PPM을 소모함. |
| 무릉 | 기체 반응로 | 혁동 기체 & 식양 기체 | 2.0 & 1.0 | 작동 기체 | 10.0 | 2.0 | 1.0 | 0.5 | 30.0 | 50.0 | 기체 분산기를 활용한 산성 환경 내에서만 가능 |
| 무릉 | 기체 반응로 | 기체 형식양 & 기체 형동 | 1.0 & 1.0 | 맑은 기체 휘동 또는 탁한 기체 휘동 | 11.0 | 2.0 | 2.0 (50% 맑은 / 50% 탁한) | 1.0 | 60.0 (기댓값: 맑은 30 + 탁한 30) | 50.0 | 회당 50% 확률로 맑은 기체 휘동 2, 50% 확률로 탁한 기체 휘동 2. 설비 1대당 입력: 기체 형식양 30 PPM & 기체 형동 30 PPM. 탁한 기체 휘동은 정제기에서 맑은 기체 휘동으로 전환. 환경 조건 없음. |
 
 
## 기타
| 해금 지역 | 생산 시설명 | 소모 재료(Input) | 소모 개수 | 생산 품목 (Output) | 공정 단계 (Tier) | 생산 시간 (초) | 회당 생산량 | 초당 생산량 (PPS) | 분당 생산량 (PPM) | 비고 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 4번 협곡 | 열에너지 뱅크 | 배터리류 | 1.0 | 전력 | 1.0 | 40.0 | 배터리 별 전력 발전량이 다름 | 0.025 | 1.5 |  |
| 무릉 | 기체 분산기 | 기체류 | 분당 6.0 이상 | 환경 | 9.0 | 0.0 | 설비 주변에 환경을 조성함 | 0.0 | 0.0 | 기체를 6 PPM 이상 투입하면 환경 조성. 비활성 기체 → 안정 환경, 산성 기체 → 산성 환경. 서로 다른 환경은 겹칠 수 없음 |
| 무릉 | 명회로 | 식양 기체 | 분당 6.0 이상 | 명 환경 또는 회 환경 (영역 1개) | 9.0 | 10.0 | 식양 기체 입력 포트를 남쪽으로 볼 때 서쪽에 5×5 영역 1개 조성 (10초마다 변환 시도) | 0.0 | 0.0 | 명회로에서 명/회 모드를 선택하며, 식양 기체 6 PPM 이상 투입 시 환경 조성. 같은 위치에 최대 4중첩(완전 중첩만, 부분 중첩 불가). 명·회 혼합 중첩 시 형 영역 생성(최대 레벨 2: 40% / 80%, 식양 → 형식양, 적동 조각 → 형동). 명 환경: 식양 → 명형 식양, 적동 조각 → 명형 적동. 회 환경: 식양 → 회형 식양, 적동 조각 → 회형 적동. 시도당 확률 1중첩 20% / 2중첩 40% / 3중첩 60% / 4중첩 100%. 직선 벨트(5칸) = 시도 1회, 영역 내 벨트를 구불구불하게 배치하면 최대 5회. 전력 소모 없음 |
| 무릉 | 분화 명회로 | 식양 기체 | 분당 6.0 이상 | 명 환경 또는 회 환경 (영역 2개) | 9.0 | 10.0 | 식양 기체 입력 포트를 남쪽으로 볼 때 서쪽과 북쪽에 5×5 영역 각 1개, 총 2개 조성 (10초마다 변환 시도) | 0.0 | 0.0 | 두 영역의 모드(명/회)를 각각 독립적으로 선택. 식양 기체 소모량은 일반 명회로와 동일(6 PPM)하므로 영역 1개당 3 PPM 효율. 각 영역은 해당 위치의 중첩 수에 1씩 기여. 그 외 변환 규칙은 명회로와 동일. 전력 소모 없음 |
| 무릉 | 정수 노드 | 오염수 | 30.0 | 양정 폐액 | 1.0 | 0.0 | 1.0 | 0.0 | 1.0 | 내부 처리 속도는 사실상 무제한이지만 입력 포트 3개·출력 포트 1개라 파이프 처리량(120 PPM)에 병목: 오염수 입력 최대 360 PPM(3×120), 양정 폐액 출력 최대 120 PPM. 30:1 비율상 360 PPM 입력 → 12 PPM 출력이므로 입력 쪽이 실제 한계. 단 1개만 설치 가능 |
---
 
