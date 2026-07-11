const $ = (s) => document.querySelector(s);
let selectedJob = null;
let poller = null;
let pendingDeleteJob = null;
let inspectionController = null;
let openFolderEnabled = false;

const escapeHtml = (value='') => value.replace(/[&<>'"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[c]));
const bytes = n => n < 1024 ? `${n} B` : n < 1048576 ? `${(n/1024).toFixed(1)} KB` : `${(n/1048576).toFixed(1)} MB`;
const when = iso => iso ? new Date(iso).toLocaleString([], {dateStyle:'short', timeStyle:'short'}) : '';
const newTreeNode = () => ({directories:{},files:[]});

function renderFileTree(files, jobId) {
  const root = newTreeNode();
  files.forEach(file => {
    const parts = file.path.split('/');
    const filename = parts.pop();
    let node = root;
    parts.forEach(part => { node.directories[part] ||= newTreeNode(); node = node.directories[part]; });
    node.files.push({...file, filename});
  });
  const renderNode = node => {
    const folders = Object.keys(node.directories).sort().map(name => `<details class="tree-folder" open><summary><span class="tree-folder-icon">▸</span><span>${escapeHtml(name)}</span></summary><div class="tree-children">${renderNode(node.directories[name])}</div></details>`).join('');
    const fileRows = node.files.sort((a,b)=>a.filename.localeCompare(b.filename)).map(file => `<a class="tree-file" href="/api/jobs/${jobId}/files/${file.path.split('/').map(encodeURIComponent).join('/')}"><span class="tree-file-icon">└─</span><span class="tree-file-name">${escapeHtml(file.filename)}</span><span class="tree-file-size">${bytes(file.size)}</span></a>`).join('');
    return folders + fileRows;
  };
  return `<div class="file-tree">${renderNode(root)}</div>`;
}
const statusBadge = job => ['completed','deleted'].includes(job.status) ? '' : `<span class="badge ${job.status}">${job.status}</span>`;
const jobActions = job => job.status === 'deleted'
  ? `<div class="job-actions"><button class="job-action forget-job" type="button" aria-label="Forget deleted job ${escapeHtml(job.filename)}" title="Remove deleted job record"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg></button></div>`
  : `<div class="job-actions"><button class="job-action open-job-folder" type="button" aria-label="Open file location for ${escapeHtml(job.filename)}" title="Open file location"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 6.5h6l2 2h10v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><path d="M3 8.5v-2a2 2 0 0 1 2-2h4l2 2h4"/></svg></button><button class="job-action delete-job" type="button" aria-label="Delete ${escapeHtml(job.filename)}" title="Delete job"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M9 7V4h6v3m3 0-1 13H7L6 7m4 4v5m4-5v5"/></svg></button></div>`;

function applyTheme(theme) {
  const dark = theme === 'dark';
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';
  $('#theme-toggle').setAttribute('aria-pressed', String(dark));
  $('#theme-toggle').setAttribute('aria-label', dark ? 'Enable light mode' : 'Enable dark mode');
  $('#theme-label').textContent = dark ? 'Light mode' : 'Dark mode';
}

let savedTheme = 'light';
try { savedTheme = localStorage.getItem('mineru-theme') || 'light'; } catch {}
applyTheme(savedTheme);
$('#theme-toggle').onclick = () => {
  const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  applyTheme(next);
  try { localStorage.setItem('mineru-theme', next); } catch {}
};

async function api(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) { const body = await response.json().catch(()=>({})); throw new Error(body.detail || `Request failed (${response.status})`); }
  return response.json();
}

async function loadJobs() {
  try {
    const jobs = await api('/api/jobs');
    $('#health').className = 'health ok'; $('#health').innerHTML = '<span></span> MinerU ready';
    $('#jobs').innerHTML = jobs.length ? jobs.map(job => `<article class="job ${job.status}" data-id="${job.id}" data-name="${escapeHtml(job.filename)}" data-deleted="${job.status === 'deleted'}"><div class="job-icon">${escapeHtml(job.filename.split('.').pop().toUpperCase())}</div><div><div class="job-name">${escapeHtml(job.filename)}</div><div class="job-meta">${when(job.created_at)} · ${job.status === 'deleted' ? 'Deleted' : `${job.page_count ? `${job.page_count} ${escapeHtml(job.count_unit)} · ` : ''}${escapeHtml(job.settings.backend)}`}</div></div>${statusBadge(job)}${jobActions(job)}</article>`).join('') : '<div class="empty">No jobs yet. Select a document to begin.</div>';
    document.querySelectorAll('.job').forEach(el => { if (el.dataset.deleted !== 'true') el.onclick = () => selectJob(el.dataset.id); });
    document.querySelectorAll('.open-job-folder').forEach(button => button.onclick = event => { event.stopPropagation(); const job = button.closest('.job'); openJobFolder(job.dataset.id); });
    document.querySelectorAll('.delete-job').forEach(button => button.onclick = event => { event.stopPropagation(); const job = button.closest('.job'); showDeleteDialog(job.dataset.id, job.dataset.name); });
    document.querySelectorAll('.forget-job').forEach(button => button.onclick = event => { event.stopPropagation(); const job = button.closest('.job'); forgetJobRecord(job.dataset.id); });
  } catch { $('#health').className = 'health'; $('#health').innerHTML = '<span></span> Server unavailable'; }
}

async function selectJob(id) {
  selectedJob = id;
  const job = await api(`/api/jobs/${id}`);
  $('#details').classList.remove('hidden');
  $('#detail-title').textContent = job.filename;
  $('#detail-status').textContent = job.status;
  $('#detail-status').className = `badge ${job.status}`;
  $('#command').textContent = job.command || 'Preparing command…';
  $('#page-count').textContent = job.page_count ? `${job.page_count} ${job.count_unit}` : 'Page count unavailable';
  $('#batch-progress').textContent = job.total_batches > 1 ? `Native window ${job.current_batch || 1} of ${job.total_batches} · ${job.block_size} pages/window` : `${job.block_size} pages/window`;
  const log = $('#log'); const atBottom = log.scrollHeight - log.scrollTop - log.clientHeight < 35;
  log.textContent = job.log || 'Waiting for output…'; if (atBottom) log.scrollTop = log.scrollHeight;
  const active = ['queued','running'].includes(job.status);
  $('#cancel').classList.toggle('hidden', !active);
  if (job.status === 'completed') {
    await loadFiles(id);
  } else {
    $('#file-count').textContent = '';
    $('#open-location').classList.add('hidden');
    $('#outputs').innerHTML = '<div class="empty">Generated files will be checked when this job is completed.</div>';
  }
  clearTimeout(poller);
  if (active) poller = setTimeout(() => { selectJob(id); loadJobs(); }, 1200);
}

async function loadFiles(id) {
  const files = await api(`/api/jobs/${id}/files`);
  $('#file-count').textContent = `${files.length} file${files.length===1?'':'s'}`;
  $('#open-location').classList.toggle('hidden', !files.length);
  $('#open-location').onclick = () => fetch(`http://localhost:8091/open?job=${encodeURIComponent(id)}`, {mode:'no-cors'}).catch(() => alert('The Explorer bridge is not running. Run start.ps1 to restart MinerU Local.'));
  $('#outputs').innerHTML = files.length ? renderFileTree(files, id) : '<div class="empty">No output files were produced.</div>';
}

function openJobFolder(id) {
  fetch(`http://localhost:8091/open?job=${encodeURIComponent(id)}`, {mode:'no-cors'}).catch(() => alert('The Explorer bridge is not running. Run start.ps1 to restart MinerU Local.'));
}

function showDeleteDialog(id, name) {
  pendingDeleteJob = id;
  $('#delete-job-name').textContent = name;
  $('#delete-error').textContent = '';
  $('#delete-confirm').disabled = false;
  $('#delete-confirm').textContent = 'Delete job and files';
  $('#delete-dialog').showModal();
  $('#delete-cancel').focus();
}

async function forgetJobRecord(id) {
  try {
    await api(`/api/jobs/${id}/record`, {method:'DELETE'});
    if (selectedJob === id) { selectedJob = null; $('#details').classList.add('hidden'); }
    await loadJobs();
  } catch (error) {
    alert(error.message);
  }
}

$('#delete-confirm').onclick = async () => {
  if (!pendingDeleteJob) return;
  const id = pendingDeleteJob;
  $('#delete-confirm').disabled = true;
  $('#delete-confirm').textContent = 'Deleting…';
  try {
    await api(`/api/jobs/${id}`, {method:'DELETE'});
    $('#delete-dialog').close();
    pendingDeleteJob = null;
    if (selectedJob === id) { selectedJob = null; $('#details').classList.add('hidden'); clearTimeout(poller); }
    await loadJobs();
  } catch (error) {
    $('#delete-error').textContent = error.message;
    $('#delete-confirm').disabled = false;
    $('#delete-confirm').textContent = 'Delete job and files';
  }
};

$('#delete-dialog').addEventListener('close', () => { if ($('#delete-dialog').returnValue === 'cancel') pendingDeleteJob = null; });

async function inspectSelectedFile(file) {
  if (!file) return;
  if (inspectionController) inspectionController.abort();
  inspectionController = new AbortController();
  $('#upload-token').value = '';
  $('#start-page').value = '';
  $('#end-page').value = '';
  $('#file-label').textContent = `${file.name} — scanning…`;
  $('#page-range-note').textContent = 'Uploading locally and counting pages…';
  $('#form-error').textContent = '';
  $('#submit').disabled = true;
  const data = new FormData(); data.append('file', file);
  try {
    const result = await api('/api/inspect', {method:'POST', body:data, signal:inspectionController.signal});
    $('#upload-token').value = result.upload_token;
    $('#file-label').textContent = result.filename;
    if (result.page_count) {
      $('#start-page').value = 0;
      $('#end-page').value = result.page_count - 1;
      $('#page-range-note').textContent = `${result.page_count} ${result.count_unit} detected · zero-based range 0–${result.page_count - 1}`;
    } else {
      $('#page-range-note').textContent = 'Page count unavailable; leave the range blank to process the full document.';
    }
  } catch (error) {
    if (error.name !== 'AbortError') {
      $('#file-label').textContent = file.name;
      $('#form-error').textContent = error.message;
      $('#page-range-note').textContent = 'Document scan failed; choose the file again.';
    }
  } finally {
    $('#submit').disabled = !$('#upload-token').value;
  }
}

$('#file').onchange = e => inspectSelectedFile(e.target.files[0]);
const drop = $('#drop-zone');
['dragenter','dragover'].forEach(name => drop.addEventListener(name,e=>{e.preventDefault();drop.classList.add('drag')}));
['dragleave','drop'].forEach(name => drop.addEventListener(name,e=>{e.preventDefault();drop.classList.remove('drag')}));
drop.addEventListener('drop', e => { if(e.dataTransfer.files.length){ $('#file').files=e.dataTransfer.files; inspectSelectedFile(e.dataTransfer.files[0]); }});
$('#backend').onchange = e => $('#effort-wrap').classList.toggle('hidden', e.target.value !== 'hybrid-engine');
$('#refresh').onclick = loadJobs;
$('#cancel').onclick = async () => { if(selectedJob){ await api(`/api/jobs/${selectedJob}/cancel`, {method:'POST'}); selectJob(selectedJob); }};
$('#copy-log').onclick = async () => {
  const text = $('#log').textContent;
  const status = $('#copy-status');
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    const area = document.createElement('textarea');
    area.value = text; area.style.position = 'fixed'; area.style.opacity = '0';
    document.body.appendChild(area); area.select(); document.execCommand('copy'); area.remove();
  }
  status.textContent = 'Copied';
  $('#copy-log').textContent = '✓ Copied';
  setTimeout(() => { status.textContent = ''; $('#copy-log').textContent = '⧉ Click to copy'; }, 1800);
};
$('#job-form').onsubmit = async e => {
  e.preventDefault(); $('#form-error').textContent=''; $('#submit').disabled=true; $('#submit').firstChild.textContent='Uploading… ';
  try { const data = new FormData(e.target); if ($('#upload-token').value) data.delete('file'); const job = await api('/api/jobs',{method:'POST',body:data}); e.target.reset(); $('#file-label').textContent='Choose a document'; $('#page-range-note').textContent='Zero-based; populated after the document is scanned.'; await loadJobs(); selectJob(job.id); }
  catch(err){ $('#form-error').textContent=err.message; }
  finally { $('#submit').disabled=false; $('#submit').firstChild.textContent='Run MinerU '; }
};

async function initialize() {
  try {
    const config = await api('/api/config');
    openFolderEnabled = Boolean(config.open_folder_enabled);
  } catch {}
  document.documentElement.classList.toggle('no-open-folder', !openFolderEnabled);
  loadJobs();
  setInterval(loadJobs, 5000);
}
initialize();
