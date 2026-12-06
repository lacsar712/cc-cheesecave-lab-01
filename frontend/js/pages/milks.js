/* 奶酪成熟窖 · 鲜奶收罐（含阿尔普合罐班：两源合罐 / 乙案账册升正 / 三面同码） */
(function () {
  const api = "/api/milks";
  const title = "鲜奶收罐";

  async function refresh() {
    const rows = await CC.get(api);
    CC.renderTable(document.getElementById("data-table"), rows.items || [], ["id", "status", "note"]);
    const sum = await CC.get(api + "/summary");
    document.getElementById("summary-box").textContent = JSON.stringify(sum, null, 2);
  }

  /* ---------------- 阿尔普合罐班面板 ---------------- */
  const MergePanel = {
    tanks: [],

    setOut(msg, ok) {
      const out = document.getElementById("merge-action-out");
      if (!msg) {
        out.classList.add("hidden");
        out.textContent = "";
        return;
      }
      out.classList.remove("hidden", "out-ok", "out-err");
      out.classList.add(ok ? "out-ok" : "out-err");
      out.textContent = msg;
    },

    async loadMergeable() {
      const data = await CC.get("/api/milks/mergeable");
      this.tanks = data.items || [];
      const placeholder = '<option value="">— 选择源罐 —</option>';
      const opts = this.tanks.map((t) => {
        const state = t.mergeable
          ? "可并"
          : "不可并：" + (t.block_code || t.status || "");
        return '<option value="' + CC.esc(t.tank_no) + '"' + (t.mergeable ? "" : " disabled") + ">" +
          CC.esc(t.tank_no) + " · " + CC.esc(t.farm || "") + " · " +
          (Number(t.liters) || 0) + "L · " + CC.esc(t.status || "") + "（" + state + "）</option>";
      }).join("");
      const a = document.getElementById("merge-source-a");
      const b = document.getElementById("merge-source-b");
      const keepA = a.value;
      const keepB = b.value;
      a.innerHTML = placeholder + opts;
      b.innerHTML = placeholder + opts;
      if (keepA && this.tanks.some((t) => t.tank_no === keepA && t.mergeable)) a.value = keepA;
      if (keepB && this.tanks.some((t) => t.tank_no === keepB && t.mergeable)) b.value = keepB;
    },

    async loadList() {
      const data = await CC.get("/api/milks/merges");
      const items = data.items || [];
      const box = document.getElementById("merge-list-box");
      if (!items.length) {
        box.innerHTML = '<p class="muted">暂无合罐记录。收奶台选定两个可并源罐后点「甲案 · 同事务合罐」。</p>';
        return;
      }
      const writer = CC.isWriter();
      const rows = items.map((it) => {
        const badge = it.complete
          ? '<span class="badge badge-formal">正式</span>'
          : '<span class="badge badge-incomplete">未齐</span>';
        const codeCls = it.complete ? "code-ok" : "code-bad";
        const code = '<span class="code-tag ' + codeCls + '">' + CC.esc(it.code) + "</span>";
        const edge = (it.missing_sources && it.missing_sources.length)
          ? '<span class="missing-src">缺源代号：' + it.missing_sources.map(CC.esc).join("、") + "</span>"
          : '<span class="muted">两源边齐（' + it.edge_count + "/2）</span>";
        const canPromote = it.mode === "beta" && it.state === "INTENT" && !it.complete;
        const promote = canPromote
          ? '<button type="button" class="btn-mini btn-warn btn-promote" data-no="' + CC.esc(it.merge_no) + '"' +
            (writer ? "" : " disabled") + ">原子升正</button>"
          : "";
        return '<tr class="merge-row ' + (it.complete ? "row-formal" : "row-incomplete") +
          '" data-no="' + CC.esc(it.merge_no) + '" tabindex="0" role="button" aria-label="查看合罐详情 ' + CC.esc(it.merge_no) + '">' +
          "<td class=\"mono\">" + CC.esc(it.merge_no) + "</td>" +
          "<td>" + badge + "</td>" +
          "<td>" + CC.esc(it.status || it.state || "") + '<br><span class="muted">' + CC.esc(it.mode || "") + "</span></td>" +
          '<td class="mono">' + (it.source_tank_nos || []).map(CC.esc).join(" + ") + "</td>" +
          "<td>" + edge + "</td>" +
          '<td>' + code + '<div class="code-text muted">' + CC.esc(CC.mergeCodeText(it.reason_code || it.code)) + "</div></td>" +
          "<td>" + promote + "</td>" +
          "</tr>";
      }).join("");
      box.innerHTML = '<table class="merge-table"><thead><tr>' +
        "<th>合罐号</th><th>徽记</th><th>状态/模式</th><th>源对</th><th>注销边</th><th>拒因码（列表/详情/进度/灯同）</th><th>操作</th>" +
        "</tr></thead><tbody>" + rows + "</tbody></table>";
      box.querySelectorAll("tr.merge-row").forEach((tr) => {
        tr.addEventListener("click", (e) => {
          if (e.target.closest("button")) return;
          this.showDetail(tr.dataset.no);
        });
        tr.addEventListener("keydown", (e) => {
          if (e.key === "Enter" || e.key === " ") { e.preventDefault(); this.showDetail(tr.dataset.no); }
        });
      });
      box.querySelectorAll("button.btn-promote").forEach((btn) => {
        btn.addEventListener("click", (e) => {
          e.stopPropagation();
          this.promote(btn.dataset.no);
        });
      });
    },

    async showDetail(no) {
      const box = document.getElementById("merge-detail-box");
      box.innerHTML = '<p class="muted">加载合罐详情 ' + CC.esc(no) + " …</p>";
      const data = await CC.get("/api/milks/merges/" + encodeURIComponent(no)).catch((e) => ({ __error: e }));
      if (data.__error) {
        box.innerHTML = '<p class="flash err">详情读取失败：' + CC.esc(data.__error.message || String(data.__error)) + "</p>";
        return;
      }
      const m = data.merge;
      if (!m) {
        box.innerHTML = '<p class="flash err">' + CC.esc(data.error || "MERGE_NOT_FOUND") +
          ' <span class="code-tag code-bad">' + CC.esc(data.code || "MERGE_NOT_FOUND") + "</span></p>";
        return;
      }
      const edges = m.edges || [];
      const edgeBody = edges.length
        ? edges.map((e) => "<tr>" +
            '<td class="mono">' + CC.esc(e.source_tank_no) + "</td>" +
            "<td>" + CC.esc(e.edge_kind || "source_cancel") + "</td>" +
            '<td><span class="chip ok">' + CC.esc(e.status || "已注销") + "</span></td>" +
            "<td>" + CC.esc(e.actor || "") + "</td>" +
            '<td class="mono">' + CC.esc(e.created_at || "") + "</td>" +
          "</tr>").join("")
        : '<tr><td colspan="5" class="edge-missing">⚠ 复核附页：milk_merge_edge 注销边 0 行 —— 合罐未齐；' +
          "缺源代号：" + ((m.missing_sources && m.missing_sources.length) ? m.missing_sources.map(CC.esc).join("、") : "未知") +
          "（同面拒因码 " + CC.esc(m.reason_code || m.code) + "）。甲案下此笔应已整笔回滚；遗留半行只标未齐、不计正式。</td></tr>";

      const kv = (label, val) => '<div><b>' + label + "：</b>" + (val == null || val === "" ? '<span class="muted">—</span>' : CC.esc(String(val))) + "</div>";
      box.innerHTML =
        '<div class="merge-detail-head">' +
          (m.complete ? '<span class="badge badge-formal">正式</span>' : '<span class="badge badge-incomplete">未齐</span>') +
          '<span class="mono" style="font-size:14px;font-weight:700">' + CC.esc(m.merge_no) + "</span>" +
          '<span class="code-tag ' + (m.complete ? "code-ok" : "code-bad") + '">' + CC.esc(m.code) + "</span>" +
          '<span class="muted">' + CC.esc(CC.mergeCodeText(m.reason_code || m.code)) + "</span>" +
        "</div>" +
        '<div class="detail-grid">' +
          kv("模式", m.mode) +
          kv("状态", m.status || m.state) +
          kv("奶量升", m.liters) +
          kv("经手", m.actor) +
          kv("创建时间", m.created_at) +
          kv("更新时间", m.updated_at) +
          kv("合后主罐", m.has_main_tank ? (m.main_tank_no || m.merge_no) + "（" + (m.main_tank_status || "?") + "）" : "无（正式表零改）") +
          kv("账册状态", m.ledger ? m.ledger.state + " / " + m.ledger.ledger_no : "无账册（甲案）") +
          kv("凭证状态", m.voucher ? m.voucher.state + " / " + m.voucher.voucher_no + "（自报 edge_complete=" + m.voucher.edge_complete + " 不作数）" : "无凭证（甲案）") +
        "</div>" +
        '<div class="kv-block"><h3>复核附页 · 两源注销边（milk_merge_edge，UNIQUE(merge_no, source_tank_no) + 源代号全局唯一）</h3>' +
        '<table class="edge-table"><thead><tr><th>源罐代号</th><th>边种</th><th>边状态</th><th>落账经手</th><th>落账时间</th></tr></thead>' +
        "<tbody>" + edgeBody + "</tbody></table></div>" +
        (m.ledger ? '<div class="kv-block"><h3>切流账册 milk_merge_ledger</h3><pre class="mono">' + CC.esc(JSON.stringify(m.ledger, null, 2)) + "</pre></div>" : "") +
        (m.voucher ? '<div class="kv-block"><h3>旁路凭证 milk_merge_voucher</h3><pre class="mono">' + CC.esc(JSON.stringify(m.voucher, null, 2)) + "</pre></div>" : "");
    },

    async submitMerge(mode) {
      const a = document.getElementById("merge-source-a").value;
      const b = document.getElementById("merge-source-b").value;
      const no = document.getElementById("merge-no").value.trim();
      if (!a || !b) { this.setOut("请选定两个源罐（下拉中仅「可并」源罐可选；不可并项已禁用并标注码）。", false); return; }
      if (a === b) { this.setOut("MERGE_PAIR_INVALID：两个源罐必须是不同的 tank_no。", false); return; }
      const body = { source_tank_nos: [a, b] };
      if (no) body.merge_no = no;
      this.setOut(mode === "intent" ? "乙案：意图写入切流账册 + 物化旁路凭证（正式表零改）…" : "甲案：BEGIN IMMEDIATE 单事务写主行 + 两源边 + 源注销…", true);
      try {
        const url = mode === "intent" ? "/api/milks/merge/intent" : "/api/milks/merge";
        const data = await CC.post(url, body);
        const m = data.merge || {};
        if (mode === "intent") {
          this.setOut("乙案意图已沉账册 " + (m.ledger_no || m.merge_no || "") + "，旁路凭证 " + (m.voucher_no || "") +
            " 已物化；milk_merge / milk_tank 正式表零改。列表中点「原子升正」后凝乳才改读合后集合。码=" + (m.code || "MERGE_SOURCE_EDGE_MISSING"), true);
        } else {
          this.setOut("甲案合罐成功：" + m.merge_no + " 合罐主行与两条源注销边在同一事务落齐，两源罐已注销，正式计数 +1。码=" + (data.code || m.code || "MERGE_READY"), true);
        }
        document.getElementById("merge-no").value = "";
        await this.refreshAll();
        if (m.merge_no) await this.showDetail(m.merge_no);
        CC.renderMergeLamp();
      } catch (ex) {
        const code = ex.code || ex.reasonCode || "MERGE_REJECTED";
        const missing = (ex.missingSources && ex.missingSources.length) ? "；缺源代号：" + ex.missingSources.join("、") : "";
        this.setOut("合罐被拒 [" + code + "] " + ex.message + missing +
          "\n处置：甲案已整笔回滚（milk_merge 主行 / milk_merge_edge 注销边 / milk_tank 状态皆零改），两源罐详情仍显示可并，可换源对或重试。", false);
        await this.refreshAll();
        CC.renderMergeLamp();
      }
    },

    async promote(no) {
      this.setOut("乙案原子升正 " + no + "：同事务补正式主行 + 两源边 + 源注销，账册/凭证转 PROMOTED…", true);
      try {
        const data = await CC.post("/api/milks/merge/promote", { merge_no: no });
        const m = data.merge || {};
        this.setOut("升正成功 " + no + "（码=" + (data.code || m.code || "MERGE_READY") + "）：凝乳切割改读合后集合，两源罐改读已注销集合，两套读引用完成分叉切换。", true);
        await this.refreshAll();
        await this.showDetail(no);
        CC.renderMergeLamp();
      } catch (ex) {
        const code = ex.code || ex.reasonCode || "MERGE_REJECTED";
        this.setOut("升正被拒 [" + code + "] " + ex.message, false);
        await this.refreshAll();
        CC.renderMergeLamp();
      }
    },

    async reconcile() {
      const out = document.getElementById("merge-reconcile-out");
      out.classList.remove("hidden");
      out.textContent = "跨表联查对账中…";
      const data = await CC.get("/api/milks/merge/reconcile");
      const r = data.reconciliation || {};
      out.textContent = JSON.stringify({
        title: r.title,
        formal_count: r.formal_count,
        half_edge_count: r.half_edge_count,
        balanced: r.balanced,
        reject_code: r.reject_code,
        items: (r.items || []).map((i) => ({
          merge_no: i.merge_no, code: i.code, badge: i.badge, complete: i.complete,
          source_tank_nos: i.source_tank_nos, edge_sources: i.edge_sources,
          missing_sources: i.missing_sources, edge_count: i.edge_count,
          mode: i.mode, status: i.status, main_tank_status: i.main_tank_status
        })),
        joint: r.joint
      }, null, 2);
      CC.flash(r.balanced
        ? "对账平衡：正式 " + r.formal_count + " 笔，注销边无半边"
        : "对账发现 " + r.half_edge_count + " 笔未齐/半边，正式计数一律不涨（" + r.reject_code + "）", !r.balanced);
      CC.renderMergeLamp();
    },

    async refreshAll() {
      await Promise.all([this.loadMergeable(), this.loadList()]);
      CC.renderMergeLamp();
    },

    bind() {
      const form = document.getElementById("merge-form");
      form.addEventListener("submit", (e) => {
        e.preventDefault();
        this.submitMerge("alpha").catch((err) => CC.flash(err, true));
      });
      document.getElementById("btn-merge-intent").addEventListener("click", () => {
        this.submitMerge("intent").catch((err) => CC.flash(err, true));
      });
      document.getElementById("btn-merge-refresh-sources").addEventListener("click", () => {
        this.loadMergeable().catch((e) => CC.flash(e, true));
      });
      document.getElementById("btn-merge-list-refresh").addEventListener("click", () => {
        this.loadList().catch((e) => CC.flash(e, true));
      });
      document.getElementById("btn-reconcile").addEventListener("click", () => {
        this.reconcile().catch((e) => CC.flash(e, true));
      });
    },

    init() {
      this.bind();
      this.refreshAll().catch((e) => CC.flash(e, true));
    }
  };

  function bind() {
    CC.wireChrome();
    document.getElementById("btn-refresh").onclick = () => refresh().catch((e) => CC.flash(e, true));
    document.getElementById("action-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        const fd = new FormData(e.target);
        const body = {};
        fd.forEach((v, k) => { body[k] = v; });
        await CC.post(api, body);
        CC.flash(title + "已写入", false);
        e.target.reset();
        await refresh();
      } catch (ex) { CC.flash(ex, true); }
    };
    document.getElementById("btn-cross").onclick = async () => {
      try {
        const ref = document.getElementById("cross-ref").value.trim();
        const out = await CC.get("/api/gate/snapshot?ref=" + encodeURIComponent(ref));
        document.getElementById("cross-out").textContent = JSON.stringify(out, null, 2);
        CC.renderReadiness(document.getElementById("readiness-box"), out.readiness);
      } catch (ex) { CC.flash(ex, true); }
    };
  }
  function start() {
    bind();
    setTimeout(async () => {
      try {
        await CC.boot(title);
        MergePanel.init();
        await refresh();
      }
      catch (e) { CC.flash(e, true); }
    }, 50);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
