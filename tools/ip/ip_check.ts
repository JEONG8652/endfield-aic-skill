// endfield-factory: IndustrialPlanner 안에서 청사진 JSON 을 읽고 시뮬레이션해 흐름을 보고한다.
// tools/ip_roundtrip.py 가 IP clone 에 잠시 복사해 `npx tsx` 로 실행한다(IP 코드는 복사하지 않음).
// 사용: npx tsx --tsconfig tsconfig.app.json <this> <blueprint.json> <seconds>
// 출력(JSON 한 줄): { ok, stage?, entityCount, diagnostics, power, perMinute: { "out:<entityId>": {itemId: n} , "in:<entityId>": ... } }
import { readFileSync } from "node:fs";
import { normalizeBlueprintDocument } from "@/shared/blueprints/blueprint-document-codec";
import { createRegistryContract } from "@/registry";
import { runBlueprintSimulation } from "@/tests/simulation/blueprint-runner";

const file = process.argv[2]!;
const seconds = Number(process.argv[3] ?? "240");
const bp = normalizeBlueprintDocument(JSON.parse(readFileSync(file, "utf8")));
if (!bp) {
  console.log(JSON.stringify({ ok: false, stage: "normalize" }));
  process.exit(0);
}
const rep = await runBlueprintSimulation({ blueprint: bp, registry: createRegistryContract(), maxDurationSeconds: seconds });

// 앞 절반은 채워지는 시간으로 보고 버린다. 뒤 절반의 이동량을 분당으로 바꾼다.
const t0 = seconds / 2;
const flows: Record<string, Record<string, number>> = {};
for (const t of rep.ticks) {
  if (t.elapsedSimulationSeconds < t0) continue;
  for (const tr of t.transfers) {
    for (const [role, slot] of [["out", tr.sourceSlotId], ["in", tr.targetSlotId]] as const) {
      const key = `${role}:${slot.split("/")[0]!.replace("device:", "")}`;
      const bucket = (flows[key] ??= {});
      bucket[tr.itemType] = (bucket[tr.itemType] ?? 0) + tr.amount;
    }
  }
}
const perMinute = Object.fromEntries(Object.entries(flows).map(([k, v]) =>
  [k, Object.fromEntries(Object.entries(v).map(([i, n]) => [i, +(n * 60 / (seconds - t0)).toFixed(3)]))]));
console.log(JSON.stringify({
  ok: true,
  entityCount: rep.blueprint.entityCount,
  diagnostics: rep.topology.diagnostics,
  power: rep.topology.totalPowerDemand,
  perMinute,
}));
