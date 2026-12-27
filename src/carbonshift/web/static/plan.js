// Reads a Terraform plan or state file in the browser and keeps only what the
// calculation needs. Names, tags, addresses and secrets never leave the computer.

const PROVIDERS = ["aws", "google", "azurerm"];
const prefix = (type) => PROVIDERS.find((p) => type.startsWith(`${p}_`));

// fields: the attribute names the engine reads. Returns the plan to send, and the
// real addresses in the same order as the resources in it.
export function strip(text, fields) {
  let data;
  try {
    data = JSON.parse(text);
  } catch {
    throw new Error("This is not a JSON file. Run: terraform show -json tfplan > plan.json");
  }
  const allowed = new Set(fields);
  const found = data?.format_version ? fromPlan(data) : Array.isArray(data?.resources) ? fromState(data) : null;
  if (!found) throw new Error("This is not a Terraform plan or state. Run: terraform show -json tfplan > plan.json");

  const usable = found.filter((r) => typeof r.type === "string" && prefix(r.type) && r.mode !== "data");
  return {
    addresses: usable.map((r) => r.address),
    plan: {
      format_version: "1.0",
      planned_values: {
        root_module: {
          resources: usable.map((r, i) => ({ address: `resource ${i}`, type: r.type, values: keep(r.values ?? {}, allowed) })),
        },
      },
      configuration: { provider_config: regions(data) },
    },
  };
}

function fromPlan(data) {
  const all = [];
  const visit = (module) => {
    all.push(...(module?.resources ?? []));
    (module?.child_modules ?? []).forEach(visit);
  };
  visit(data.values?.root_module ?? data.planned_values?.root_module);
  return all;
}

function fromState(data) {
  return data.resources.flatMap((r) =>
    (r.instances ?? []).map((instance, i) => ({
      address: `${r.module ? `${r.module}.` : ""}${r.type}.${r.name}${r.instances.length > 1 ? `[${instance.index_key ?? i}]` : ""}`,
      mode: r.mode,
      type: r.type,
      values: instance.attributes,
    })),
  );
}

function keep(value, allowed) {
  if (Array.isArray(value)) return value.map((v) => keep(v, allowed));
  if (value === null || typeof value !== "object") return value;
  return Object.fromEntries(
    Object.entries(value)
      .filter(([name, v]) => allowed.has(name) && v !== null)
      .map(([name, v]) => [name, keep(v, allowed)]),
  );
}

// The region of each provider block, also when it comes from a variable
function regions(data) {
  const blocks = data.configuration?.provider_config ?? {};
  const result = {};
  for (const provider of PROVIDERS) {
    const expression = blocks[provider]?.expressions?.region;
    const variable = expression?.references?.find((r) => r.startsWith("var."))?.slice(4);
    const region = expression?.constant_value ?? data.variables?.[variable]?.value;
    if (typeof region === "string") result[provider] = { expressions: { region: { constant_value: region } } };
  }
  return result;
}
