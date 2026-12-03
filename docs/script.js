"use strict";
const $ = (id) => document.getElementById(id);
let payload, chart;
const el = (tag, text) => {
    const e = document.createElement(tag);
    if (text !== undefined) e.textContent = text;
    return e;
};

function high(x) {
    return x?.has_ranking
        ? Math.max(
            0,
            ...(x.ranks || []),
            ...(x.withdrawn || []),
            ...(x.early || []),
        )
        : null;
}
function history(y, g) {
    let max = null;
    const rows = [];

    for (const r of y.stages) {
        const v = high(r.groups[g]);

        if (v !== null) max = Math.max(max ?? 0, v);

        if (r.date && v !== null)
            rows.push({
                stage: r.stage,
                date: r.date,
                rank: max,
            });
    }
    return rows;
}
function table(node, headers, rows) {
    node.replaceChildren();
    let head = el("thead"),
    tr = el("tr");
    headers.forEach((h) => tr.append(el("th", h)));
    head.append(tr);
    node.append(head);
    let body = el("tbody");
    rows.forEach((row) => {
        let t = el("tr");
        row.forEach((v) => {
        let c = el("td");
        if (v instanceof Node) c.append(v);
        else c.textContent = v;
        t.append(c);
        });
        body.append(t);
    });
    node.append(body);
}
function update() {
    const y = payload.years[$("year").value],
        g = $("group").value,
        groups = payload.groups,
        years = Object.keys(payload.years).sort((a, b) => b - a);
    if (!y) return;
    $("personal-group-badge").textContent = `目前所組：${groups[g]}`;
    const latestStage = y.stages.length
        ? Math.max(...y.stages.map(r => r.stage))
        : null;

    $('current-stage').textContent = latestStage !== null
        ? `第 ${latestStage} 階段`
        : '尚未公布';


    $('cards').replaceChildren();

    for (const [key, name] of Object.entries(groups)) {
        const h = history(y, key);
        const last = h.at(-1);

        const d = el('div');
        d.className = 'metric';

        d.append(
            el('h3', name),
            el('small', '目前已備取到'),
            el('b', last ? `第 ${last.rank} 名` : '待補')
        );

        $('cards').append(d);
    }
    let sets = years
        .map((yr, i) => ({
        label: yr + " 學年度",
        data: history(payload.years[yr], g)
            .map((r) => ({ x: r.stage, y: r.rank }))
            .sort((a, b) => a.x - b.x),
        borderColor: [
            "#2165a5",
            "#b45309",
            "#12816e",
            "#8055ae",
            "#607080",
            "#ba4668",
        ][i % 6],
        pointRadius: 2,
        stepped: "after",
        spanGaps: false,
        }))
        .filter((s) => s.data.length);
    if (chart) chart.destroy();
    $("chartmsg").textContent = !sets.length
        ? "沒有可核對的順位資料。"
        : !window.Chart
        ? "圖表元件無法載入；請使用下方表格。"
        : "";
    if (window.Chart && sets.length)
        chart = new Chart($("chart"), {
        type: "line",
        data: { datasets: sets },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
            x: {
                type: "linear",
                min: 1,
                ticks: {
                    precision: 0
                },
                title: {
                    display: true,
                    text: "備取階段"
                },
            },
            y: {
                beginAtZero: true,
                title: { display: true, text: "已知最高備取順位" },
            },
            },
        },
        });
    const rank = Number($("rank").value);
    let rows = years.map((yr) => {
        let h = history(payload.years[yr], g),
        last = h.at(-1),
        hit = h.find((r) => r.rank >= rank);
        return [
        yr,
        last ? `${last.rank}` : "待補",
        hit && rank > 0 ? `${hit.date} / 第${hit.stage}階段` : "未備取到",
        ];
    });
    table($("compare"), ["年度", "目前已備取到", "第X階段備取到"], rows);
    let h = history(y, g),
        last = h.at(-1);
    $("personal").textContent =
        Number.isInteger(rank) && rank > 0 && last
        ? last.rank >= rank
            ? "已知進度達到或超過該順位；仍須確認本人是否實際獲通知。"
            : `距已知最高順位差 ${rank - last.rank} 名。`
        : "請輸入有效順位，並選擇有榜單的年度及所組。";
}
async function init() {
    try {
        let r = await fetch("data/waitlist.json", { cache: "no-cache" });
        if (!r.ok) throw Error("尚未產生資料");
        payload = await r.json();
        let years = Object.keys(payload.years).sort((a, b) => b - a);
        const updatedTime = payload.updated_at
        ? new Date(payload.updated_at).toLocaleString('sv-SE', {
            timeZone: 'Asia/Taipei',
            year: 'numeric',
            month: '2-digit',
            day: '2-digit',
            hour: '2-digit',
            minute: '2-digit'
        }).replaceAll('-', '/')
        : '尚未執行';
        $("status").textContent =
        `最後掃描：${updatedTime || "尚未執行"}`;
        if (!years.length) {
        $("status").textContent =
            "尚未執行爬蟲。請依 README 執行 python scraper/update.py --full。";
        return;
        }
        for (const y of years) $("year").append(new Option(y + " 學年度", y));
        $('group-tabs').replaceChildren();
        $('group').value = 'cs';

        for (const [key, name] of Object.entries(payload.groups)) {
            const button = el('button', name);

            button.type = 'button';
            button.className = 'group-tab';
            button.dataset.group = key;

            button.classList.toggle(
                'active',
                key === $('group').value
            );

            button.setAttribute(
                'aria-pressed',
                String(key === $('group').value)
            );

            button.addEventListener('click', () => {
                $('group').value = key;

                document.querySelectorAll('.group-tab').forEach(tab => {
                    const active = tab.dataset.group === key;

                    tab.classList.toggle('active', active);
                    tab.setAttribute('aria-pressed', String(active));
                });

                update();
            });

            $('group-tabs').append(button);
        }
        ["year", "rank"].forEach((id) =>
        $(id).addEventListener(id === "rank" ? "input" : "change", update),
        );
        update();
    } catch (e) {
        $("status").textContent =
        "讀取失敗：" + e.message + "。請以 HTTP 伺服器開啟網站。";
    }
}
init();
