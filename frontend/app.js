const $ = (id) => document.getElementById(id);
let energyChart, energyChart2, currentRecords = [];
let uploadInProgress = false;
let selectedFileHash = "";
let processedFileHashes = new Set(JSON.parse(localStorage.getItem("ecomind-upload-hashes") || "[]"));
let carbonChart, machineChart;

function toast(message) {
  const el = $("toast"); el.textContent = message; el.classList.add("show");
  setTimeout(() => el.classList.remove("show"), 3000);
}
function number(value) { return Number(value || 0).toLocaleString("en-IN", {maximumFractionDigits: 2}); }
async function api(path, options={}) {
  const response = await fetch(path, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = data.detail;
    if (typeof detail === "string") throw new Error(detail);
    if (detail?.message) throw new Error(detail.message);
    throw new Error("Request failed");
  }
  return data;
}
function setChart(canvasId, existing, labels, values) {
  if (existing) existing.destroy();
  const canvas = $(canvasId);
  if (!canvas || typeof Chart === "undefined") return null;
  return new Chart(canvas, {
    type:"line",
    data:{labels,datasets:[{label:"Energy (kWh)",data:values,borderColor:"#d8b66a",backgroundColor:"rgba(216,182,106,.10)",fill:true,tension:.35,pointRadius:3,pointBackgroundColor:"#55c58a"}]},
    options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false}},scales:{
      x:{grid:{color:"rgba(130,150,135,.08)"},ticks:{color:"#829087",font:{size:9},maxRotation:0}},
      y:{grid:{color:"rgba(130,150,135,.10)"},ticks:{color:"#829087",font:{size:9}}}
    }}
  });
}
function renderInsights(items) {
  $("insightList").innerHTML = items.length ? items.slice(0,3).map(x=>`<div class="insight-item"><span class="priority">${x.priority}</span><strong>${escapeHtml(x.title)}</strong><p>${escapeHtml(x.reason)}</p></div>`).join("") : '<p class="muted">Upload data to receive recommendations.</p>';
  $("recommendationList").innerHTML = items.length ? items.map(x=>`<div class="stack-item"><span class="priority">${x.priority}</span><strong>${escapeHtml(x.title)}</strong><p>${escapeHtml(x.reason)}<br><br><b>Suggested action:</b> ${escapeHtml(x.action)}</p></div>`).join("") : '<p class="muted">No recommendations available.</p>';
}
function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
}
async function loadDashboard() {
  try {
    const d = await api("/api/dashboard");
    $("energyKpi").innerHTML = `${number(d.energy_kwh)} <small>kWh</small>`;
    $("carbonKpi").innerHTML = `${number(d.emissions_kg_co2e)} <small>kg CO₂e</small>`;
    $("resourceCarbon").innerHTML = `${number(d.energy_kwh)} <small>kWh input</small>`;
    $("waterKpi").innerHTML = `${number(d.water_liters)} <small>L</small>`;
    $("fuelKpi").innerHTML = `${number(d.fuel_liters)} <small>L</small>`;
    $("machineKpi").innerHTML = `${number(d.machines)} <small>machines</small>`;
    $("factoryKpi").textContent = number(d.factories);
    $("productionKpi").innerHTML = `${number(d.production_units)} <small>units</small>`;
    $("efficiencyKpi").innerHTML = `${number(d.energy_efficiency)} <small>units/kWh</small>`;
    $("predictedKpi").innerHTML = `${number(d.predicted_energy_kwh)} <small>kWh</small>`;
    $("scoreKpi").innerHTML = `${number(d.sustainability?.score)} <small>/100</small>`;
    $("scoreGrade").textContent = `Grade ${d.sustainability?.grade || "N/A"} · ${d.sustainability?.trend?.length || 0} measured periods`;
    $("chartEmpty").style.display = d.trend.length ? "none" : "grid";
    const labels = d.trend.map(x=>x.date), values = d.trend.map(x=>x.energy_kwh);
    energyChart = setChart("energyChart", energyChart, labels, values);
    energyChart2 = setChart("energyChart2", energyChart2, labels, values);
    const [recs, recent] = await Promise.all([api("/api/recommendations"),api("/api/records/recent?limit=8")]);
    renderInsights(recs.recommendations);
    currentRecords = recent;
    $("recentRows").innerHTML = recent.length ? recent.slice(0,6).map(r=>`<tr><td>${escapeHtml(r.machine)}</td><td>${escapeHtml(r.factory)}</td><td>${new Date(r.timestamp).toLocaleString()}</td><td>${number(r.energy_kwh)} kWh</td></tr>`).join("") : '<tr><td colspan="4" class="muted">No readings yet. Upload the sample CSV to begin.</td></tr>';
    await loadDirectories();
    await loadAllRecords();
  } catch (e) { toast(e.message); }
}
async function loadDirectories() {
  const [factories,machines] = await Promise.all([api("/api/factories"),api("/api/machines")]);
  $("factoryList").innerHTML = factories.length ? factories.map(f=>`<div class="stack-item"><strong>${escapeHtml(f.name)}</strong><p>${escapeHtml(f.location)}</p></div>`).join("") : '<p class="muted">No factories registered. Import a CSV to create demo entries.</p>';
  $("machineList").innerHTML = machines.length ? machines.map(m=>`<div class="stack-item"><strong>${escapeHtml(m.name)}</strong><p>${escapeHtml(m.machine_type)} · Factory #${m.factory_id}</p></div>`).join("") : '<p class="muted">No machines registered.</p>';
}
async function loadAllRecords() {
  const rows = await api("/api/records/recent?limit=100");
  currentRecords = rows;
  $("allRows").innerHTML = rows.length ? rows.map(r=>`<tr><td>${escapeHtml(r.machine)}</td><td>${escapeHtml(r.factory)}</td><td>${new Date(r.timestamp).toLocaleString()}</td><td>${number(r.energy_kwh)}</td><td>${number(r.water_liters)}</td><td>${number(r.production_units)}</td></tr>`).join("") : '<tr><td colspan="6" class="muted">No records found.</td></tr>';
}
async function runForecast() {
  try {
    const result = await api("/api/forecast?periods=7");
    $("forecastMethod").textContent = result.method;
    $("forecastList").innerHTML = result.predictions?.length ? result.predictions.map(p=>`<div class="forecast-row"><span>${p.date}</span><strong>${number(p.energy_kwh)} kWh</strong></div>`).join("") : `<p class="muted">${escapeHtml(result.message || "No forecast available.")}</p>`;
  } catch(e) { toast(e.message); }
}
async function runAnomalies() {
  try {
    const result = await api("/api/anomalies");
    $("anomalySummary").textContent = `${result.method} · ${(result.anomalies||[]).length} flagged reading(s)`;
    $("anomalyList").innerHTML = result.anomalies?.length ? result.anomalies.map(a=>`<div class="stack-item"><span class="priority">${a.severity}</span><strong>${escapeHtml(a.machine)} · ${number(a.energy_kwh)} kWh</strong><p>${new Date(a.timestamp).toLocaleString()} · Record #${a.record_id}</p></div>`).join("") : `<p class="muted">${escapeHtml(result.message || "No anomalies were flagged by this model. This does not prove all readings are normal.")}</p>`;
  } catch(e) { toast(e.message); }
}
async function sha256File(file) {
  const bytes = await file.arrayBuffer();
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(digest)).map(b => b.toString(16).padStart(2,"0")).join("");
}
$("csvFile").addEventListener("change",async()=>{
  if (uploadInProgress) {
    $("uploadStatus").textContent = "Analysis is in progress.";
    return;
  }
  const file = $("csvFile").files[0];
  selectedFileHash = "";
  if (!file) {
    $("uploadBtn").disabled = true;
    $("uploadStatus").textContent = "Required: timestamp, factory_name, machine_name, energy_kwh";
    return;
  }
  if (!file.name.toLowerCase().endsWith(".csv")) {
    $("uploadBtn").disabled = true;
    $("uploadStatus").textContent = "Please select a CSV file.";
    return;
  }
  try {
    selectedFileHash = await sha256File(file);
    if (processedFileHashes.has(selectedFileHash)) {
      $("uploadBtn").disabled = true;
      $("uploadBtn").textContent = "Upload & analyse";
      $("uploadStatus").textContent = "This file has already been uploaded and analysed. Please select a new CSV file.";
      toast("This file has already been uploaded and analysed. Please select a new CSV file.");
    } else {
      $("uploadBtn").disabled = uploadInProgress;
      $("uploadStatus").textContent = "Ready to analyse.";
    }
  } catch {
    $("uploadBtn").disabled = true;
    $("uploadStatus").textContent = "Unable to read the selected file.";
  }
});
$("uploadBtn").addEventListener("click", async()=>{
  if (uploadInProgress) return;
  const file = $("csvFile").files[0];
  if (!file) { toast("Choose a CSV file first."); return; }
  if (!selectedFileHash) selectedFileHash = await sha256File(file);
  if (processedFileHashes.has(selectedFileHash)) {
    $("uploadStatus").textContent = "This file has already been uploaded and analysed. Please select a new CSV file.";
    toast("This file has already been uploaded and analysed. Please select a new CSV file.");
    $("uploadBtn").disabled = true;
    return;
  }
  uploadInProgress = true;
  const form = new FormData(); form.append("file",file);
  $("uploadBtn").disabled = true; $("uploadBtn").textContent = "Analysing...";
  $("uploadStatus").textContent = "Uploading and analysing file...";
  try {
    const result = await api("/api/upload",{method:"POST",body:form});
    processedFileHashes.add(selectedFileHash);
    localStorage.setItem("ecomind-upload-hashes", JSON.stringify([...processedFileHashes]));
    $("uploadStatus").textContent = `${result.records_imported} records imported successfully. ${result.duplicate_records || 0} duplicate records skipped.`;
    toast(result.message); await loadDashboard(); await runForecast(); await runAnomalies();
  } catch(e) {
    $("uploadStatus").textContent = e.message;
    toast(e.message);
    if (e.message === "This file has already been uploaded and analysed. Please select a new CSV file.") {
      processedFileHashes.add(selectedFileHash);
      localStorage.setItem("ecomind-upload-hashes", JSON.stringify([...processedFileHashes]));
    }
  } finally {
    uploadInProgress = false;
    $("uploadBtn").textContent = "Upload & analyse";
    $("uploadBtn").disabled = processedFileHashes.has(selectedFileHash);
  }
});
$("forecastBtn").addEventListener("click",runForecast);
$("anomalyBtn").addEventListener("click",runAnomalies);
$("refreshBtn").addEventListener("click",()=>{loadDashboard();toast("Dashboard refreshed.");});
$("resetBtn").addEventListener("click",()=>{
  $("resetModal").hidden = false;
});
$("reportsResetBtn").addEventListener("click",()=>{
  $("resetModal").hidden = false;
});
$("cancelResetBtn").addEventListener("click",()=>{
  $("resetModal").hidden = true;
});
$("resetModal").addEventListener("click",(event)=>{
  if (event.target === $("resetModal")) $("resetModal").hidden = true;
});
$("confirmResetBtn").addEventListener("click",async()=>{
  const button = $("confirmResetBtn");
  button.disabled = true;
  button.textContent = "Clearing...";
  try {
    const result = await api("/api/reset",{method:"POST"});
    $("resetModal").hidden = true;
    currentRecords = [];
    await loadDashboard();
    await runForecast();
    await runAnomalies();
    toast(result.message);
  } catch (e) {
    toast(e.message);
  } finally {
    button.disabled = false;
    button.textContent = "Clear all data";
  }
});
$("exportBtn").addEventListener("click",()=>{
  if (!currentRecords.length) { toast("No records to export."); return; }
  window.location.href="/api/export/csv";
});
async function loadAdvancedResourceData() {
  try {
    const [dashboard, carbon, optimization] = await Promise.all([
      api("/api/dashboard"), api("/api/carbon/forecast?periods=7"), api("/api/optimization")
    ]);
    const carbonLabels = carbon.predictions.map(x => x.date);
    const carbonValues = carbon.predictions.map(x => x.emissions_kg_co2e);
    carbonChart = setChart("carbonChart", carbonChart, carbonLabels, carbonValues);
    const machineLabels = dashboard.machine_comparison.map(x => x.machine);
    const machineValues = dashboard.machine_comparison.map(x => x.energy_kwh);
    machineChart = setChart("machineChart", machineChart, machineLabels, machineValues);
    $("optimizationList").innerHTML = optimization.estimated_savings.length
      ? optimization.estimated_savings.map(x => `<div class="stack-item"><span class="priority">estimate</span><strong>${escapeHtml(x.action)}</strong><p>${number(x.potential_kwh)} kWh / ${number(x.potential_cost)} cost units · ${escapeHtml(x.basis)}</p></div>`).join("")
      : '<p class="muted">Upload data to generate optimization estimates.</p>';
  } catch (e) { toast(e.message); }
}
async function loadAlertCenter() {
  try {
    const alerts = await api("/api/alerts");
    const target = $("anomalyList");
    if (alerts.length) {
      target.innerHTML = alerts.slice(0,8).map(a => `<div class="stack-item"><span class="priority">${escapeHtml(a.severity)}</span><strong>${escapeHtml(a.title)}</strong><p>${escapeHtml(a.description)}</p></div>`).join("");
    }
  } catch (e) { /* Alerts are supplementary. */ }
}
const savedTheme = localStorage.getItem("ecomind-theme");
if (savedTheme === "light") document.documentElement.classList.add("light");
$("themeBtn").addEventListener("click",()=>{
  document.documentElement.classList.toggle("light");
  localStorage.setItem("ecomind-theme", document.documentElement.classList.contains("light") ? "light" : "dark");
});
function navigate(section) {
  document.querySelectorAll(".page-section").forEach(x=>x.classList.toggle("active",x.id===section));
  document.querySelectorAll(".nav-item").forEach(x=>x.classList.toggle("active",x.dataset.section===section));
  const names={overview:"Overview",energy:"Energy analytics",intelligence:"AI intelligence",resources:"Resources & carbon",factories:"Factories & machines",reports:"Reports & data"};
  $("pageTitle").textContent=names[section]||"Overview";
  if(section==="energy")runForecast();
  if(section==="intelligence"){runAnomalies();loadAdvancedResourceData();loadAlertCenter();api("/api/recommendations").then(x=>renderInsights(x.recommendations)).catch(()=>{});}
  if(section==="resources")loadAdvancedResourceData();
  if(section==="factories")loadDirectories();
  if(section==="reports")loadAllRecords();
}
document.querySelectorAll(".nav-item").forEach(b=>b.addEventListener("click",()=>navigate(b.dataset.section)));
document.querySelectorAll("[data-go]").forEach(b=>b.addEventListener("click",()=>navigate(b.dataset.go)));
$("todayLabel").textContent = new Date().toLocaleDateString(undefined,{day:"2-digit",month:"short",year:"numeric"});
loadDashboard();
