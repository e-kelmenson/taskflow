const metricDefinitions = [
  ["Total", "total_jobs"],
  ["Pending", "pending_jobs"],
  ["Processing", "processing_jobs"],
  ["Waiting to retry", "retry_wait_jobs"],
  ["Completed", "completed_jobs"],
  ["Failed", "failed_jobs"],
];

const metricsElement = document.querySelector("#metrics");
const jobsTableBody = document.querySelector("#jobs-table-body");
const messageElement = document.querySelector("#dashboard-message");
const updatedElement = document.querySelector("#last-updated");
const refreshButton = document.querySelector("#refresh-button");

function createMetricCard(label, value) {
  const card = document.createElement("article");
  card.className = "metric-card";

  const labelElement = document.createElement("p");
  labelElement.className = "metric-label";
  labelElement.textContent = label;

  const valueElement = document.createElement("p");
  valueElement.className = "metric-value";
  valueElement.textContent = value;

  card.append(labelElement, valueElement);
  return card;
}

function renderMetrics(summary) {
  metricsElement.replaceChildren(
    ...metricDefinitions.map(([label, key]) =>
      createMetricCard(label, summary[key] ?? 0),
    ),
  );
}

function formatDate(value) {
  if (!value) {
    return "—";
  }

  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

function createCell(text, className = "") {
  const cell = document.createElement("td");
  cell.textContent = text;

  if (className) {
    cell.className = className;
  }

  return cell;
}

function renderJobs(jobs) {
  jobsTableBody.replaceChildren();

  if (jobs.length === 0) {
    const row = document.createElement("tr");
    const cell = document.createElement("td");
    cell.colSpan = 5;
    cell.className = "empty-row";
    cell.textContent = "No jobs have been submitted yet.";
    row.append(cell);
    jobsTableBody.append(row);
    return;
  }

  for (const job of jobs) {
    const row = document.createElement("tr");

    const idCell = createCell(job.job_id, "job-id");
    idCell.title = job.job_id;

    const statusCell = document.createElement("td");
    const statusPill = document.createElement("span");
    statusPill.className = `status-pill status-${job.status.toLowerCase()}`;
    statusPill.textContent = job.status;
    statusCell.append(statusPill);

    row.append(
      idCell,
      createCell(job.job_type),
      statusCell,
      createCell(formatDate(job.created_at)),
    );

    const resultCell = document.createElement("td");
    if (job.status === "COMPLETED") {
      const link = document.createElement("a");
      link.className = "result-link";
      link.href = `/jobs/${encodeURIComponent(job.job_id)}/result`;
      link.textContent = "Download";
      resultCell.append(link);
    } else {
      resultCell.textContent = "—";
    }

    row.append(resultCell);
    jobsTableBody.append(row);
  }
}

async function fetchJson(url) {
  const response = await fetch(url);

  if (!response.ok) {
    throw new Error(`Request failed (${response.status}) for ${url}`);
  }

  return response.json();
}

async function refreshDashboard() {
  refreshButton.disabled = true;
  messageElement.classList.remove("error");
  messageElement.textContent = "Refreshing dashboard…";

  try {
    const [summary, jobs] = await Promise.all([
      fetchJson("/metrics/jobs/summary"),
      fetchJson("/jobs?limit=20&offset=0"),
    ]);

    renderMetrics(summary);
    renderJobs(jobs);

    messageElement.textContent = "";
    updatedElement.textContent =
      `Updated ${new Intl.DateTimeFormat(undefined, {
        timeStyle: "medium",
      }).format(new Date())}`;
  } catch (error) {
    messageElement.classList.add("error");
    messageElement.textContent =
      `Could not load dashboard data: ${error.message}`;
  } finally {
    refreshButton.disabled = false;
  }
}

refreshButton.addEventListener("click", refreshDashboard);
refreshDashboard();
window.setInterval(refreshDashboard, 10_000);