// Клиент страницы оценки кода: отправляет код в POST /api/evaluate и показывает результат.

const EXAMPLES = {
  good: `using System;
using System.Collections.Generic;

namespace Samples
{
    /// <summary>
    /// Стек с ограниченной ёмкостью.
    /// </summary>
    /// <typeparam name="T">Тип элементов.</typeparam>
    public sealed class BoundedStack<T>
    {
        private readonly List<T> items;
        private readonly int capacity;

        public BoundedStack(int capacity)
        {
            if (capacity <= 0)
            {
                throw new ArgumentOutOfRangeException(nameof(capacity));
            }

            this.capacity = capacity;
            this.items = new List<T>(capacity);
        }

        public int Count => this.items.Count;

        public bool IsFull => this.items.Count == this.capacity;

        public void Push(T item)
        {
            if (this.IsFull)
            {
                throw new InvalidOperationException("Stack is full.");
            }

            this.items.Add(item);
        }

        public T Pop()
        {
            if (this.items.Count == 0)
            {
                throw new InvalidOperationException("Stack is empty.");
            }

            var last = this.items[this.items.Count - 1];
            this.items.RemoveAt(this.items.Count - 1);
            return last;
        }
    }
}`,
  bad: `using System;
using System.IO;
using System.Linq;
using System.Text;
public class data_processor {
public int x; public string S;
public static int process(int[] a,int m,bool f,string s){
int r=0;int unused=5;
for(int i=0;i<a.Length;i++){
if(a[i]>0){if(f){if(a[i]%2==0){r+=a[i];}else{if(m>0&&a[i]>m||s=="x"){r-=a[i];}else{r+=a[i]*2;}}}
else{while(r>100){r=r/2;}}}
else if(a[i]<0){switch(m){case 1:r++;break;case 2:r--;break;case 3:r*=2;break;default:r=0;break;}}
}
try{var t=File.ReadAllText(s);r+=t.Length;}catch(Exception e){}
return r;}
}`,
};

const CRITERIA = [
  ["correctness", "Корректность"],
  ["complexity", "Сложность"],
  ["style", "Стиль"],
  ["reliability", "Надёжность"],
];

const METRICS = [
  ["codeLines", "Строк кода"],
  ["methods", "Методов"],
  ["maxComplexity", "Макс. цикломатическая сложность"],
  ["maxNesting", "Макс. вложенность"],
  ["maxMethodTokens", "Самый длинный метод, токенов"],
  ["maxLineLength", "Самая длинная строка"],
  ["minMaintainabilityIndex", "Мин. индекс сопровождаемости"],
  ["styleWarnings", "Замечаний по стилю"],
  ["reliabilityWarnings", "Предупреждений надёжности"],
  ["emptyCatches", "Пустых catch"],
];

const $ = (id) => document.getElementById(id);
const code = $("code");
const button = $("evaluate");
const formatButton = $("format");
let lastResult = null; // последний результат оценки — для сравнения «до/после форматирования»

const color = (v) => (v >= 7 ? "var(--good)" : v >= 4 ? "var(--mid)" : "var(--bad)");
const fmt = (v) => (v === null || v === undefined ? "–" : v.toFixed(1));

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "style") node.style.cssText = v;
    else node.setAttribute(k, v);
  }
  for (const c of children) node.append(c);
  return node;
}

// before — результат оценки до форматирования (или null): тогда показывается колонка сравнения.
function render(data, before = null) {
  $("results").hidden = false;
  $("warning").hidden = !data.warning;
  $("warning").textContent = data.warning ?? "";

  const model = data.scores?.model ?? {};
  const formula = data.scores?.formula ?? {};
  $("overall").textContent = fmt(model.overall);
  $("overall").style.color = model.overall != null ? color(model.overall) : "";

  const badges = $("badges");
  badges.replaceChildren(
    el("span", { class: "badge " + (data.compiles ? "ok" : "err") },
      data.compiles ? "компилируется" : `не компилируется (${data.compilerErrors})`),
  );
  if (data.scores?.truncated) {
    badges.append(el("span", { class: "badge", title: "Модель видит первые 128 и последние ~380 токенов" },
      `длинный код: ${data.scores.tokens} токенов, середина не учтена`));
  }
  const timing = data.scores ? `анализ ${Math.round(data.analysisMs)} мс, модель ${Math.round(data.scores.elapsedMs)} мс`
                             : `анализ ${Math.round(data.analysisMs)} мс`;
  badges.append(el("span", { class: "badge" }, timing));

  const prev = before?.scores?.model ?? null;
  document.querySelector(".before-col").hidden = !prev;
  const rows = [...CRITERIA, ["overall", "Итоговая"]];
  $("scores").replaceChildren(...rows.map(([key, name]) => {
    const v = model[key];
    const fill = v == null ? "" : `width:${v * 10}%;background:${color(v)}`;
    const row = el("tr", {},
      el("td", {}, key === "overall" ? el("b", {}, name) : name),
      el("td", { class: "num" }, fmt(v)),
      el("td", { class: "bar" }, el("div", { class: "track" }, el("div", { class: "fill", style: fill }))),
      el("td", { class: "num muted" }, key === "correctness" || key === "overall" ? "–" : fmt(formula[key])));
    if (prev) {
      const p = prev[key];
      const cell = el("td", { class: "num muted" }, fmt(p));
      if (p != null && v != null && Math.abs(v - p) >= 0.05) {
        const d = v - p;
        cell.append(el("span", { class: "delta " + (d > 0 ? "delta-up" : "delta-down") },
          (d > 0 ? "→ +" : "→ ") + d.toFixed(1)));
      }
      row.append(cell);
    }
    return row;
  }));

  $("metrics").replaceChildren(...METRICS.map(([key, name]) =>
    el("div", {}, el("dt", {}, name), el("dd", {}, String(data.metrics[key])))));

  const total = data.diagnostics.reduce((s, d) => s + d.count, 0);
  $("diag-count").textContent = total ? `(${total})` : "";
  $("diagnostics").replaceChildren(...(data.diagnostics.length
    ? data.diagnostics.map((d) => el("li", { class: "group-" + d.group },
        el("code", {}, d.id), el("span", {}, d.title), el("span", { class: "count" }, "×" + d.count)))
    : [el("li", { class: "muted" }, "Нарушений не найдено")]));
}

async function post(url, body) {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error ?? data.detail ?? res.statusText);
  return data;
}

async function busy(message, action) {
  button.disabled = formatButton.disabled = true;
  $("status").textContent = message;
  try {
    await action();
    $("status").textContent = "";
  } catch (e) {
    $("status").textContent = "Ошибка: " + e.message;
  } finally {
    button.disabled = formatButton.disabled = false;
  }
}

async function evaluate() {
  if (!code.value.trim()) return;
  await busy("Оценка…", async () => {
    const source = code.value;
    lastResult = await post("/api/evaluate", { code: source });
    lastResult.source = source;
    render(lastResult);
  });
}

// Форматирование: оценка исходного кода (если ещё не было) → форматирование → оценка заново и сравнение.
async function format() {
  if (!code.value.trim()) return;
  await busy("Форматирование…", async () => {
    const source = code.value;
    const before = lastResult?.source === source ? lastResult : await post("/api/evaluate", { code: source });
    const { code: formatted, changed } = await post("/api/format", { code: source });
    if (!changed) {
      render(before);
      $("status").textContent = "Код уже отформатирован.";
      return;
    }
    code.value = formatted;
    lastResult = await post("/api/evaluate", { code: formatted });
    lastResult.source = formatted;
    render(lastResult, before);
  });
}

button.addEventListener("click", evaluate);
formatButton.addEventListener("click", format);
code.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && e.ctrlKey) {
    e.preventDefault();
    evaluate();
  } else if (e.key === "Tab") {
    // Tab вставляет отступ, а не уводит фокус из редактора.
    e.preventDefault();
    code.setRangeText("    ", code.selectionStart, code.selectionEnd, "end");
  }
});
document.querySelectorAll("[data-example]").forEach((b) =>
  b.addEventListener("click", () => {
    code.value = EXAMPLES[b.dataset.example];
    evaluate();
  }));

// ?example=good|bad — открыть страницу сразу с оценённым примером (для демонстрации и скриншотов).
const exampleParam = new URLSearchParams(location.search).get("example");
if (exampleParam in EXAMPLES) {
  code.value = EXAMPLES[exampleParam];
  evaluate();
}
