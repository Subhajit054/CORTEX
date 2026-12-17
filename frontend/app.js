document.addEventListener("DOMContentLoaded", () => {
    const promptInput = document.getElementById("promptInput");
    const runBtn = document.getElementById("runBtn");
    const providerSelect = document.getElementById("providerSelect");
    const enableCortex = document.getElementById("enableCortex");
    const simulateFault = document.getElementById("simulateFault");
    const missionStatus = document.getElementById("missionStatus");
    const artifactViewer = document.getElementById("artifactViewer");
    const acrpLog = document.getElementById("acrpLog");
    const memoryHits = document.getElementById("memoryHits");
    const auditList = document.getElementById("auditList");
    const copyBtn = document.getElementById("copyBtn");

    let currentArtifacts = { explain: "", code: "", tests: "", pytestOut: "" };
    let activeTab = "explain";
    let stepTimers = [];

    function switchTab(tabName) {
        activeTab = tabName;
        document.querySelectorAll(".tab-btn").forEach((b) => {
            b.classList.toggle("active", b.getAttribute("data-tab") === tabName);
        });
        renderArtifact();
    }

    document.querySelectorAll(".tab-btn").forEach((btn) => {
        btn.addEventListener("click", () => switchTab(btn.getAttribute("data-tab") || "explain"));
    });

    promptInput.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !runBtn.disabled) runBtn.click();
    });

    copyBtn.addEventListener("click", () => {
        navigator.clipboard.writeText(artifactViewer.textContent || "");
        copyBtn.textContent = "Copied!";
        setTimeout(() => (copyBtn.textContent = "Copy"), 1500);
    });

    function renderArtifact() {
        artifactViewer.textContent = currentArtifacts[activeTab] || "// No output available for this view.";
    }

    function clearStepTimers() {
        stepTimers.forEach((t) => clearTimeout(t));
        stepTimers = [];
    }

    function setNodeStatus(nodeId, status, customTitle = null) {
        const el = document.getElementById(nodeId);
        if (!el) return;
        const s = status.toLowerCase();
        const num = nodeId.split("_")[1];

        el.classList.remove("pending", "running", "verifying", "recovering", "verified", "failed");
        el.classList.add(s);

        const badge = el.querySelector(".node-badge");
        if (badge) {
            badge.className = `node-badge ${s}`;
            badge.textContent = status;
        }

        const iconChar = s === "verified" ? "✓" : s === "failed" ? "✕" : s === "running" ? "⟳" : num;
        const titleEl = el.querySelector(".node-title");
        if (titleEl) {
            const cleanText = customTitle || titleEl.textContent.replace(/^[1-4✓✕⟳]\s*/, "");
            titleEl.innerHTML = `<span class="step-icon">${iconChar}</span> ${cleanText}`;
        }
    }

    function setArrowActive(arrowNum, active) {
        const arrow = document.getElementById(`arrow_${arrowNum}`);
        if (arrow) arrow.classList.toggle("active", active);
    }

    function startSequentialAnimation() {
        clearStepTimers();
        ["node_1", "node_2", "node_3", "node_4"].forEach((id) => setNodeStatus(id, "PENDING"));
        [1, 2, 3].forEach((n) => setArrowActive(n, false));

        missionStatus.className = "status-pill running";
        missionStatus.textContent = "EXECUTING...";
        acrpLog.textContent = "Stage 1: Parsing intent & building execution DAG...";
        artifactViewer.textContent = "// Node 1: Analyzing intent and planning cognitive DAG...";

        // Step 1: Node 1 running immediately
        setNodeStatus("node_1", "RUNNING");

        // Step 2: Tick Node 1 -> start Node 2
        stepTimers.push(setTimeout(() => {
            setNodeStatus("node_1", "VERIFIED");
            setArrowActive(1, true);
            setNodeStatus("node_2", "RUNNING");
            acrpLog.textContent = "Stage 2: Core Reasoning Agent executing...";
            artifactViewer.textContent = "// Node 1 ✓ Complete\n// Node 2: Generating solution & checking Cognitive Memory...";
        }, 1800));

        // Step 3: Start Node 3 Verification
        stepTimers.push(setTimeout(() => {
            setNodeStatus("node_2", "VERIFIED");
            setArrowActive(2, true);
            setNodeStatus("node_3", "RUNNING");
            acrpLog.textContent = "Stage 3: Running 3-Gate Verification & Trust Engine (ACRP standing by)...";
            artifactViewer.textContent = "// Node 1 ✓ Complete\n// Node 2 ✓ Complete\n// Node 3: Running deterministic AST/Pytest & Trust verification...";
        }, 4200));

        // Step 4: Start Node 4 Synthesis
        stepTimers.push(setTimeout(() => {
            setNodeStatus("node_3", "VERIFIED");
            setArrowActive(3, true);
            setNodeStatus("node_4", "RUNNING");
            acrpLog.textContent = "Stage 4: Finalizing synthesis, memory updates, and SHA-256 audit hash...";
        }, 7200));
    }

    runBtn.addEventListener("click", async () => {
        const prompt = promptInput.value.trim();
        if (!prompt) {
            promptInput.focus();
            return;
        }

        runBtn.disabled = true;
        runBtn.textContent = "Running...";
        startSequentialAnimation();

        try {
            const res = await fetch("/api/run", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    prompt: prompt,
                    provider: providerSelect.value,
                    simulate_fault: simulateFault.checked,
                    enable_cortex: enableCortex.checked
                })
            });

            if (!res.ok) {
                const err = await res.json();
                throw new Error(err.detail || "Execution failed");
            }

            const data = await res.json();
            clearStepTimers();
            [1, 2, 3].forEach((n) => setArrowActive(n, true));
            updateDashboard(data);
            await loadAuditLogs(data.mission_id);
        } catch (err) {
            clearStepTimers();
            missionStatus.className = "status-pill failed";
            missionStatus.textContent = "ERROR";
            artifactViewer.textContent = `Error: ${err.message}`;
        } finally {
            runBtn.disabled = false;
            runBtn.textContent = "Run Mission";
        }
    });

    function updateDashboard(data) {
        const statusLower = data.status.toLowerCase();
        missionStatus.className = `status-pill ${statusLower}`;
        missionStatus.textContent = data.status;

        const taskType = data.intent?.task_type?.toUpperCase() || "GENERAL";
        document.getElementById("metaMissionId").textContent = `Mission: ${data.mission_id} | Mode: ${taskType} | Provider: ${data.provider}`;
        document.getElementById("metaLatency").textContent = `Latency: ${(data.latency_ms / 1000).toFixed(2)}s`;

        let coreNode = null;
        data.nodes.forEach((n, idx) => {
            setNodeStatus(n.node_id, n.status, `Node ${idx + 1}: ${n.name}`);
            if (n.node_id === "node_2") coreNode = n;
        });

        if (coreNode && coreNode.recovery_notes && coreNode.recovery_notes.length > 0) {
            acrpLog.innerHTML = coreNode.recovery_notes
                .map((note) => `<div style="margin-bottom:5px;">• ${note}</div>`)
                .join("");
        } else {
            acrpLog.textContent = "Passed verification on first attempt — no ACRP recovery triggered.";
        }

        currentArtifacts = {
            explain: data.final_explanation || "",
            code: data.final_code || "",
            tests: data.final_tests || "",
            pytestOut: coreNode?.trust_report?.verification?.test_output || "No verification output (Baseline mode)."
        };

        switchTab(taskType === "CODE" ? "code" : "explain");

        const report = coreNode?.trust_report;
        const score = data.overall_trust_score || 0;
        const pct = Math.round(score * 100);

        document.getElementById("trustScoreValue").textContent = score.toFixed(2);
        const bar = document.getElementById("trustBar");
        bar.style.width = `${pct}%`;
        bar.style.background =
            score >= 0.8
                ? "linear-gradient(90deg, #06b6d4, #10b981)"
                : score >= 0.5
                ? "linear-gradient(90deg, #f59e0b, #fbbf24)"
                : "linear-gradient(90deg, #f43f5e, #ec4899)";

        const verdictEl = document.getElementById("trustVerdict");
        if (!data.enable_cortex) {
            verdictEl.className = "status-pill pending";
            verdictEl.textContent = "BASELINE (OFF)";
            document.getElementById("trustReason").textContent = "Trust & ACRP Runtime disabled (Baseline Mode).";
        } else if (report && report.accepted) {
            verdictEl.className = "status-pill verified";
            verdictEl.textContent = "VERIFIED";
            document.getElementById("trustReason").textContent = report.reason;
        } else {
            verdictEl.className = "status-pill failed";
            verdictEl.textContent = "BLOCKED";
            document.getElementById("trustReason").textContent = report ? report.reason : "Verification failed.";
        }

        if (report && report.verification) {
            const v = report.verification;
            document.getElementById("gateAst").textContent = v.ast_score === 1 ? "PASS (1.0)" : "FAIL (0.0)";
            document.getElementById("gateTests").textContent = `${v.tests_passed}/${v.tests_total}`;
            document.getElementById("gateConstraints").textContent = `${Math.round(v.constraint_score * 100)}%`;
        } else {
            document.getElementById("gateAst").textContent = "—";
            document.getElementById("gateTests").textContent = "—";
            document.getElementById("gateConstraints").textContent = "—";
        }

        if (data.memory_hits && data.memory_hits.length > 0) {
            memoryHits.innerHTML = data.memory_hits.map((m) => `<li>✔ ${m}</li>`).join("");
        } else {
            memoryHits.innerHTML = `<li class="muted">No memory hits recorded.</li>`;
        }
    }

    async function loadAuditLogs(missionId) {
        const res = await fetch(`/api/audit?mission_id=${missionId}&limit=10`);
        const data = await res.json();
        if (!data.logs || data.logs.length === 0) return;

        auditList.innerHTML = data.logs
            .map(
                (log) => `
            <div class="audit-item">
                <div><strong>${log.stage}</strong> — ${log.event_summary}</div>
                <div class="audit-hash">SHA-256: ${log.record_hash.slice(0, 36)}...</div>
            </div>
        `
            )
            .join("");
    }
});