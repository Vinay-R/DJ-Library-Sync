"use strict";
const $ = (s) => document.querySelector(s);
const key = location.hash.slice(1) || sessionStorage.getItem("setup");
if (location.hash) {
  sessionStorage.setItem("setup", key);
  history.replaceState(null, "", "/");
}
const esc = (v) =>
  String(v ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const icons = {
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/>',
  moon: '<path d="M21 13A9 9 0 0 1 11 3a9 9 0 1 0 10 10Z"/>',
  help: '<circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 1 1 4 2c-1 .7-1.5 1-1.5 2.2M12 16v.1"/>',
  lock: '<rect x="5" y="10" width="14" height="11" rx="2.5"/><path d="M8 10V7a4 4 0 1 1 8 0v3m-4 5v1"/>',
  folder:
    '<path d="M2 7V5a2 2 0 0 1 2-2h5l3 3h8a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2zm0 2h20"/>',
  next: '<path d="M4 12h16m-6-6 6 6-6 6"/>',
  back: '<path d="M20 12H4m6-6-6 6 6 6"/>',
  done: '<path d="m5 12 5 5L20 7"/>',
  close: '<path d="m6 6 12 12M6 18 18 6"/>',
  add: '<path d="M4 12h16M12 4v16"/>',
};
const icon = (name, size = 18) =>
  `<svg aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round">${icons[name]}</svg>`;
const logo = (music) =>
  `<svg viewBox="0 0 50 50" class="appicon" aria-hidden="true">${
    music
      ? '<defs><linearGradient id="red" x2="0" y2="1"><stop stop-color="#ff6375"/><stop offset="1" stop-color="#f71946"/></linearGradient></defs><rect width="50" height="50" rx="12" fill="url(#red)"/><path fill="white" d="M19 15q0-2 2-2.4l15-3q2-.4 2 1.5v22c0 7-10 7.5-10 2 0-2.8 2.5-3.7 6-4.3q1.4-.3 1.4-2V17L21.6 20v17c0 6-10.6 7.2-10.6 1.6 0-3 2.2-4 6.4-4.8Q19 33.5 19 32Z"/>'
      : '<rect width="50" height="50" rx="12" fill="#18191f"/><g fill="none" stroke="#fff" stroke-width="2.2"><rect x="13" y="13" width="24" height="24" rx="3" transform="rotate(45 25 25)"/><circle cx="25" cy="25" r="10"/><circle cx="25" cy="25" r="4"/></g>'
  }</svg>`;
const labels = [
  "Your library",
  "File storage",
  "Accounts",
  "Playlists",
  "Audio files",
  "Review & sync",
];
let step = 0,
  state,
  c,
  checked,
  preview,
  finalResult,
  busy = false,
  discovered = [],
  creds = {};
const active = () => c.library === "music";
const names = () =>
  esc(new Intl.ListFormat("en").format(Object.values(c.destinations)));
const folderNoun = () =>
  Object.keys(c.destinations).length === 1 ? "folder" : "folders";
const action = (id, text, cls = "") =>
  `<button data-do="${id}" class="${cls}">${text}</button>`;
const heading = (title, desc) =>
  `<h1 tabindex="-1">${title}</h1><p class="lede">${desc}</p>`;
const field = (id, title, extra = "") =>
  `<label>${title}<input data-field="${id}" value="${esc(c[id])}" ${extra}></label>`;
const option = (val, title, current) =>
  `<option value="${esc(val)}" ${val === current ? "selected" : ""}>${esc(title)}</option>`;
const groups = (current, skip = false) =>
  (skip ? option("", "Skip", current) : "") +
  Object.entries(c.destinations)
    .map(([id, name]) => option(id, name, current))
    .join("");
const path = (id, title, value, remove = false) =>
  `<div class="path"><input aria-label="${title}" data-path="${id}" value="${esc(value)}" placeholder="Choose a folder or type its path"><button data-do="choose" data-for="${id}">${icon("folder")}Choose</button>${remove ? `<button data-do="remove" data-for="${id}" aria-label="Remove folder">${icon("close")}</button>` : ""}</div>`;
const choice = (id, title, desc) =>
  `<button class="choice" data-do="${id}" aria-pressed="${c.library === id}">${logo(id === "music")}<span><b>${title}</b><small>${desc}</small></span><i></i></button>`;
function library() {
  return (
    heading(
      "Choose your library",
      "Where do you organize the playlists you DJ from?",
    ) +
    choice(
      "music",
      "Music on Mac",
      "Build playlists in Music, then access them in rekordbox.",
    ) +
    choice(
      "rekordbox",
      "rekordbox",
      "Import playlists directly from an XML file. Skip Music.",
    ) +
    `<section class="playlist-folders" aria-labelledby="folders-title">
      <div class="row"><h2 id="folders-title">Playlist folders</h2>
      ${action("addFolder", icon("add", 17) + "Add folder", "add-folder")}</div>
      <p>Name a folder for your Spotify playlists. Add more as needed.</p>
      <div id="folder-list">${folderFields()}</div>
    </section>`
  );
}
function folderFields() {
  const entries = Object.entries(c.destinations);
  return entries
    .map(
      ([id, name], i) => `<div class="inline">
    <label class="named">${icon("folder", 19)}
    <input aria-label="Playlist folder ${i + 1} name" data-name="${esc(id)}" maxlength="100" placeholder="Folder name" value="${esc(name)}" required></label>
    ${entries.length > 1 ? `<button data-do="removeFolder" data-for="${esc(id)}" aria-label="Remove playlist folder ${i + 1}" title="Remove from setup">${icon("close")}</button>` : ""}
  </div>`,
    )
    .join("");
}
function changeFolders(removeId) {
  const ids = Object.keys(c.destinations);
  let focusIndex = ids.length;
  if (removeId) {
    if (ids.length === 1) return;
    if (Object.values(c.playlists).includes(removeId)) {
      throw Error(
        "In Playlists, move the playlists in this folder to another folder or choose Skip first.",
      );
    }
    focusIndex = Math.min(ids.indexOf(removeId), ids.length - 2);
    delete c.destinations[removeId];
  } else {
    // Keep assignments stable when other folders are renamed or removed.
    c.destinations["folder_" + crypto.randomUUID()] = "";
  }
  checked = mirrorResult = preview = null;
  $("#folder-list").innerHTML = folderFields();
  return document.querySelectorAll("[data-name]")[focusIndex];
}
function storage() {
  return (
    heading(
      "Choose file locations",
      "Choose folders on this Mac or a connected drive. You can type a new folder name at the end of a storage path.",
    ) +
    `<div class="stack">
  <div><div class="row"><h3>Existing music</h3>${action("add", icon("add") + "Add folder", "link")}</div>
  <p class="small">We only read these folders to find tracks you already have.</p>
  ${c.music_dirs.map((v, i) => path(i, "Music folder " + (i + 1), v, true)).join("") || path(0, "Music folder 1", "")}</div>
  <div><h3>Finished tracks</h3>${path("aiff_dir", "Finished tracks", c.aiff_dir)}</div>
  <div><h3>FLAC originals</h3>${path("originals_dir", "FLAC originals", c.originals_dir)}
  <small>${state.deletes ? "The GUI keeps originals. Your existing CLI settings may delete them." : "Originals are kept by default."} ${state.tidaler ? "Apply this location to Tidaler in Audio files." : "Files selected in Finder are copied here before conversion."}</small></div>
  ${active() ? "" : `<div><h3>rekordbox XML file</h3>${path("rekordbox_xml", "rekordbox XML file", c.rekordbox_xml)}</div>`}
  <div class="pair"><label>Audio format<select data-field="output_format">${["aiff", "wav", "alac", ...(active() ? [] : ["flac"])].map((f) => option(f, f.toUpperCase(), c.output_format)).join("")}</select></label>
  ${field("download_limit", "Batch size", 'type="number" min="1" max="500"')}</div>
  <small>These settings apply to full sync and Finder imports.</small>
  <details><summary>Advanced settings</summary><div class="pair">${field("country_code", "Catalog country", 'maxlength="2"')}${field("request_interval", "Seconds between requests", 'type="number" min="0" max="60" step=".1"')}</div>
  <p>${state.ffmpeg ? "The audio converter is ready." : "Open the packaged Mac app for conversion."} Settings are stored in <code>${esc(state.configPath)}</code>.</p></details></div>`
  );
}
function credentials(id, title) {
  return `<label>${title}<input autocomplete="off" type="password" data-key="${id}" value="${esc(creds[id])}" placeholder="${state.credentials[id] ? "Saved • enter to replace" : "Paste " + title}"></label>`;
}
let accountView;
const accountName = { spotify: "Spotify", tidal: "TIDAL" };
const portalLink = (url, label) =>
  state.nativeWindow
    ? `<button class="link" data-do="copy" data-url="${esc(url)}" title="${esc(url)}">Copy ${label} link</button>`
    : `<a href="${url}" target="_blank" rel="noreferrer">${label} ↗</a>`;
function dashboard(service) {
  const label = accountName[service] + " dashboard";
  const link = portalLink(`https://developer.${service}.com/dashboard`, label);
  return state.nativeWindow
    ? `${link}, paste it into your browser’s address bar and press Return. Sign in`
    : `Open the ${link} and sign in`;
}
const permissions = (list) =>
  list.map((scope) => `<code>${esc(scope)}</code>`).join(", ");
function callbackLine(service) {
  const uri = state.callbacks[service];
  if (!uri)
    return `<p class="warning">This Mac has an invalid ${accountName[service]} redirect setting. Check the saved redirect address before connecting.</p>`;
  return `<div class="callback"><code>${esc(uri)}</code>${action("copy", "Copy address", "link")}</div>`;
}
function spotifyInstructions() {
  return `<ol class="instructions">
  <li>${dashboard("spotify")} with the <b>Premium</b> account that owns your playlists. If you already made an app for this library, open it and use the existing app instructions in step 4.</li>
  <li>Click <b>Create app</b>. Name it <b>My DJ Library</b>. For the description, try “Read my playlists to organize my personal DJ library.” Choose <b>Personal</b> if asked for a tier. If you see an API list, select <b>Web API</b> only.</li>
  <li>Under <b>Redirect URIs</b>, paste this address exactly. Click <b>Add</b> if shown. Leave optional website and mobile fields blank.
  ${callbackLine("spotify")}</li>
  <li>Review the terms, tick the agreement if you accept, then click <b>Save</b>. For an existing app, use <b>Basic Information → App details → Edit</b> to add the address above, then save.</li>
  <li>On the app overview or under <b>Settings</b>, copy <b>Client ID</b> and paste it below. Leave the Spotify client secret hidden.</li>
  <li>Click <b>${state.spotify ? "Reconnect" : "Connect"} Spotify</b>. In the new tab, approve access to private and collaborative playlists within three minutes. When you see “Authorization received”, close that tab and return here.</li>
  </ol>`;
}
function tidalInstructions() {
  return `<ol class="instructions">
  <li>${dashboard("tidal")} with your TIDAL account. On your first visit, review the guidelines and accept them if you agree.</li>
  <li>Click <b>Create New App</b>. Use a name like <b>My DJ Library</b>. If asked, describe how you use it, for example “Match tracks in my DJ library and sync my own playlists.” Already have an app for this library? Choose <b>View app</b>.</li>
  <li>Paste this address under <b>Redirect URIs</b> and click <b>Add</b> if shown. Complete the required fields, then click <b>Create</b> or <b>Save</b>. To add the address later, go to <b>View app → Settings → Edit</b> and save your changes.
  ${callbackLine("tidal")}</li>
  ${state.tidalUser ? `<li>Under <b>Settings → Edit</b>, enable user login with <b>Authorization Code</b> (PKCE) if offered. Under <b>Scopes</b>, select ${permissions(state.tidalUserScopes)} and save.</li>` : ""}
  <li>Go to <b>View app → Overview → Client Credentials</b>. Copy <b>Client ID</b> into the first field below. Return to the same app and copy <b>Client Secret</b> into the second. If hidden, click the eye icon and verify your password on TIDAL.</li>
  <li>Click <b>${state.tidal ? "Reconnect" : "Connect"} TIDAL</b>. ${state.tidalUser ? "Approve access in the new tab, then return here." : "The catalog check uses Client Credentials and usually finishes here without opening a login page."} To update TIDAL playlists too, follow the optional step below.</li>
  </ol>`;
}
function playlistAccess() {
  return `<section class="guide playlist-access">
  <h3 class="inline">${tidalLogo} TIDAL playlist access ${state.mirrors ? '<span class="ok">Login saved</span>' : ""}</h3>
  <p>Enable this to create playlists and add tracks on TIDAL. For catalog matching alone, skip to <b>Continue</b>.</p>
  <ol>
  <li>Return to the TIDAL dashboard and select the same app, then <b>View app → Settings → Edit</b>.</li>
  <li>Under <b>Redirect URIs</b>, check that this address is saved. If asked for a login flow, choose <b>Authorization Code</b> with PKCE.
  ${callbackLine("tidal")}</li>
  <li>Under <b>Scopes</b>, enable ${permissions(state.tidalScopes)}. Click <b>Save</b>.</li>
  <li>Return here and click <b>${state.mirrors ? "Reconnect playlist access" : "Authorize TIDAL playlists"}</b>. Approve the request in the new tab within three minutes, then close it and click <b>Continue</b> here.</li></ol>
  ${action("mirrors", state.mirrors ? "Reconnect playlist access" : "Authorize TIDAL playlists")}
  <p class="small">Missing the redirect or playlist write option? Skip this step and continue with catalog matching. Tidaler has its own sign-in under Audio files.</p></section>`;
}
function accountHelp(service) {
  const spotify = service === "spotify";
  return `<details class="connection-help"><summary>Having trouble with ${accountName[service]}?</summary>
 <p><b>Redirect error</b> · Compare the saved address with the one above, including the port and <code>/callback</code>. Keep <code>127.0.0.1</code>, avoid a trailing slash and click Save. The address belongs in the developer form. You don’t need to visit it.</p>
 <p><b>Login timed out</b> · Close the old approval tab. Keep setup open, click Connect again and use the newest tab.</p>
 ${
   spotify
     ? `<p><b>Access denied</b> · Check that you used the same Premium account in both tabs and copied the Client ID. The app requests ${permissions(state.spotifyScopes)}.</p>
 ${portalLink("https://developer.spotify.com/personal/documentation/web-api/concepts/apps", "Spotify’s app guide")}`
     : `<p><b>Catalog check failed</b> · Recopy both values from the same app’s Overview. Replace the saved fields and connect again.</p>
 <p><b>Playlist approval failed</b> · Check the redirect and all three playlist permissions. If your dashboard lacks those controls, leave playlist access off.</p>
 ${portalLink("https://developer.tidal.com/documentation/api-sdk/api-sdk-manage-apps", "TIDAL’s app guide")}`
 }
 </details>`;
}
function accounts() {
  accountView ??= state.spotify && !state.tidal ? "tidal" : "spotify";
  const service = accountView,
    title = accountName[service],
    spotify = service === "spotify";
  const fields = spotify
    ? credentials("SPOTIFY_CLIENT_ID", "Spotify client ID")
    : `<div class="pair">${credentials("TIDAL_CLIENT_ID", "TIDAL client ID")}${credentials("TIDAL_CLIENT_SECRET", "TIDAL client secret")}</div>`;
  return (
    heading(
      "Connect your accounts",
      "Create one developer app per service. Keep setup open as you switch between dashboards.",
    ) +
    `<div class="account-switch" role="group" aria-label="Choose account">
 ${Object.entries(accountName)
   .map(
     ([id, name]) =>
       `<button data-do="account" data-service="${id}" aria-pressed="${service === id}">${name}${state[id] ? `<span class="ok">${icon("done", 15)} Saved</span>` : ""}</button>`,
   )
   .join("")}
 </div>
 <section class="account-guide">
 <details ${state[service] ? "" : "open"}><summary>Set up your ${title} developer app</summary>
 ${spotify ? spotifyInstructions() : tidalInstructions()}</details>
 ${fields}
 <div class="account-actions">${action(service, (state[service] ? "Reconnect " : "Connect ") + title)}<small>${icon("lock", 15)} Saved on this Mac. Keep your keys private.</small></div>
 ${spotify ? "" : playlistAccess()}
 ${accountHelp(service)}
 </section>`
  );
}
function playlistRows(query = "") {
  const list = new Map(discovered.map((p) => [p.id, p]));
  Object.keys(c.playlists).forEach((id) => {
    if (!list.has(id)) list.set(id, { id, name: id, readable: true });
  });
  return (
    [...list.values()]
      .filter((p) => p.name.toLowerCase().includes(query.toLowerCase()))
      .map(
        (p) =>
          `<div class="track"><div><b>${esc(p.name)}</b><br><small>${!p.readable ? "Copy this playlist to your own account first" : p.items != null ? p.items + " tracks" : "Spotify playlist"}</small></div>
    ${p.readable || c.playlists[p.id] ? `<select data-list="${esc(p.id)}" aria-label="Folder for ${esc(p.name)}">${groups(c.playlists[p.id] || "", true)}</select>` : "<small>Unavailable</small>"}</div>`,
      )
      .join("") ||
    `<p>${query ? "No playlists match this search." : "Load Spotify playlists or add a playlist link below."}</p>`
  );
}
let mirrorResult = null,
  audioItems = [],
  audioSummary = null,
  selected = new Set(),
  stopAudio = false;
const tidalLogo =
  '<svg width="24" height="20" viewBox="0 0 30 20" aria-hidden="true" fill="currentColor"><path d="m0 5 5-5 5 5-5 5z M10 5l5-5 5 5-5 5z M20 5l5-5 5 5-5 5z M10 15l5-5 5 5-5 5z"/></svg>';
function mirrorTitle(row) {
  return (
    esc(row.name) +
    (row.remote_name
      ? `<small>On TIDAL as ${esc(row.remote_name)}</small>`
      : "")
  );
}
function mirrors() {
  const result = mirrorResult;
  let changes = "";
  if (result) {
    const applied = result.mode === "applied";
    const failed =
      result.details.filter((r) => !["verified", "preview"].includes(r.status))
        .length + result.not_planned.length;
    changes = `<div class="mirrorlist">${result.details.map((r) => `<div class="fileline"><span>${mirrorTitle(r)}</span><b>${esc(r.error || r.reason || (applied ? "Added " + r.added_count : (r.action === "create" ? "Create" : "Update") + " · +" + r.would_add))}</b></div>`).join("")}
      ${result.not_planned.map((r) => `<p>${esc(r.reason)}</p>`).join("")}</div>
      <p>${applied ? result.tracks_added + " tracks added and verified." : result.would_add + " planned additions."} ${failed ? failed + " playlists need attention." : ""}</p>`;
  }
  return `<section class="guide"><h3 class="inline">${tidalLogo} Sync to TIDAL</h3>
    <p>Mirror selected playlists as unlisted TIDAL playlists. Only missing tracks are added.</p>
    ${changes}<div class="row">${state.mirrors ? action("tidalPreview", "Preview TIDAL changes") : action("mirrors", "Authorize TIDAL playlists")}
    ${result?.can_apply ? action("tidalApply", "Sync TIDAL", "primary") : ""}</div></section>`;
}
function themeButton() {
  const dark = document.documentElement.dataset.theme === "dark";
  $("#theme").innerHTML =
    icon(dark ? "sun" : "moon", 17) + (dark ? "Light mode" : "Dark mode");
}
let fullChoice, mirrorChoice;
const ready = () => state.tidaler && state.tidalerSession && state.tidalerReady;
const fullSync = () => ready() && (fullChoice ?? true);
const withMirrors = () => state.mirrors && (mirrorChoice ?? true);
function tidalerPanel() {
  return `<section class="guide">
 <div class="row"><h3>Download with Tidaler</h3><b class="ok">${ready() ? "Ready" : ""}</b></div>
 <p>Full sync checks your library first. Tidaler gets missing tracks and FFmpeg prepares ${esc(c.output_format.toUpperCase())} files. Originals stay in ${esc(c.originals_dir)}.</p>
 ${
   state.tidaler
     ? `<div class="inline">
 ${state.tidalerReady ? '<span class="ok">Settings verified</span>' : action("tidalerSettings", "Set up Tidaler")}
 ${action("tidalerLogin", state.tidalerSession ? "Check sign-in" : "Sign in to Tidaler")}</div>
 ${state.tidalerSession ? "" : "<p>Sign in separately from the TIDAL catalog. Copy the final address from your browser into the Mac dialog, even if the page says “Oops”. Keep the address private.</p>"}`
     : "Open the Mac build to use the included Tidaler CLI."
 }
 </section>`;
}
function audioPage() {
  const format = esc(c.output_format.toUpperCase());
  const rows = audioItems
    .map(
      (
        item,
      ) => `<label class="fileline"><input type="checkbox" data-audio="${esc(item.id)}" ${selected.has(item.id) ? "checked" : ""}>
    <span>${esc(item.name)}<small>${item.exists ? "Output exists" : item.copy ? "Copy to originals" : "Original on disk"}</small></span>
    <small>${item.size < 1048576 ? Math.ceil(item.size / 1024) + " KB" : (item.size / 1048576).toFixed(1) + " MB"}</small></label>`,
    )
    .join("");
  const stats = audioSummary
    ? `<div class="guide" role="status"><b>${audioSummary.copied} copied · ${audioSummary.converted} converted · ${audioSummary.skipped} skipped · ${audioSummary.failed} failed</b>
    ${audioSummary.notes.length ? `<details><summary>File details</summary>${audioSummary.notes.map((note) => `<p>${esc(note)}</p>`).join("")}</details>` : ""}</div>`
    : "";
  return (
    heading(
      "Downloads & conversion",
      "Set up automatic downloads for Review & sync, or prepare FLAC files you already have.",
    ) +
    `<div class="stack">
    ${tidalerPanel()}<div class="row"><h3>Import from Finder · ${format}</h3>${action("step1", "Change format", "link")}</div>
    <div class="audioSource">
    <svg width="45" height="40" viewBox="0 0 42 38" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 26a8 8 0 0 1-1-16 11 11 0 0 1 21 3 7 7 0 0 1-1 14M21 15v19m-6-6 6 6 6-6"/></svg>
    <div><b>Choose FLAC originals</b><p>Keep a local copy and carry tags and artwork into the finished file.</p>
    <div class="inline">${action("pickAudio", "Choose files")}${action("pickAlbum", "Choose folder")}</div></div></div>
    <div class="row"><b>Already have the originals?</b>${action("findOriginals", "Scan originals folder", "link")}</div>
    ${stats}
    ${
      rows
        ? `<div><div class="row"><b id="selectedCount">${selected.size} selected</b>${action("toggleAudio", "Select all / none", "link")}</div>
    <div class="tracklist">${rows}</div></div>
    <div class="row" id="batchButtons">${audioItems.some((i) => i.copy) ? action("audioCopy", "Download only") : ""}
    ${action("audioConvert", audioItems.some((i) => i.copy) ? "Download & convert" : "Convert to " + format, "primary")}</div>
    <small>Up to ${c.download_limit} files per batch. Existing outputs stay untouched.</small>`
        : ""
    }
    <div class="guide"><b>Finished tracks</b><p>${esc(c.aiff_dir)}</p><small>Included automatically in your library scan. </small></div>
    </div>`
  );
}
async function runBatch(convert) {
  const batch = audioItems
    .filter((i) => selected.has(i.id))
    .slice(0, c.download_limit);
  if (!batch.length) throw Error("Select files to prepare first.");
  if (convert && !state.ffmpeg)
    throw Error("The converter is missing. Open the packaged Mac app.");
  if (
    !confirm(
      `Process ${batch.length} selected files? ${convert ? "Finished copies will be saved in " + c.aiff_dir + "." : ""} Originals stay in ${c.originals_dir}.`,
    )
  )
    return;
  stopAudio = false;
  const summary = { copied: 0, converted: 0, skipped: 0, failed: 0, notes: [] };
  const progress = $("#progress");
  progress.showModal();
  try {
    for (const [index, item] of batch.entries()) {
      if (stopAudio) break;
      $("#progressName").textContent = item.name;
      $("#progressLabel").textContent =
        (convert ? "Preparing " : "Copying ") +
        (index + 1) +
        " of " +
        batch.length;
      $("progress").value = index / batch.length;
      const res = await api("audioFile", { id: item.id, convert });
      if (res.copied) summary.copied++;
      if (res.converted) summary.converted++;
      if (res.error) summary.failed++;
      else if (res.skipped || (!res.converted && !res.copied))
        summary.skipped++;
      if (res.error || res.skipped)
        summary.notes.push(item.name + " — " + (res.error || res.skipped));
      selected.delete(item.id);
      audioItems = audioItems.filter((r) => r.id !== item.id);
    }
    state = await api("state");
  } finally {
    progress.close();
    audioSummary = summary;
    draw();
  }
  notice(
    stopAudio
      ? "Stopped after the current file."
      : summary.failed
        ? "Check File details, then reselect any files that failed."
        : "Batch complete. " +
          (selected.size ? selected.size + " selected files remain." : ""),
    summary.failed ? "error" : "",
  );
}
$("#progress").addEventListener("cancel", (e) => {
  e.preventDefault();
  stopAudio = true;
});
$("#halt").addEventListener("click", () => {
  stopAudio = true;
  $("#progressLabel").textContent = "Finishing the current file…";
});

function playlists() {
  return (
    heading(
      "Map your playlists",
      "Pick a folder for each playlist you own or collaborate on. Leave the rest on Skip.",
    ) +
    `<div class="stack"><div class="row">${action("discover", "Load from Spotify")}<b id="count">${Object.keys(c.playlists).length} selected</b></div>
    <input type="search" placeholder="Find a playlist" aria-label="Find a playlist" id="filter"><div class="tracklist">${playlistRows()}</div>
    <div><h3>Add a playlist by link</h3><div class="path"><input id="url" aria-label="Spotify playlist link" placeholder="Spotify playlist URL or ID"><select id="group" aria-label="Folder for new playlist">${groups(Object.keys(c.destinations)[0])}</select>${action("map", "Add")}</div></div>
    <div id="tidalPanel">${mirrors()}</div>
    <small>Skipping a previously mapped playlist leaves existing tracks and playlists in place.</small></div>`
  );
}
function fullReport(r, done) {
  const { download, local, tidal_sync, music_apply, rekordbox_export } =
    Object.fromEntries(
      Object.entries(r.summaries).filter(([key]) =>
        ["soft", "ok"].includes(r.stages[key]),
      ),
    );
  const issues = Object.values(r.summaries).flatMap((s) => s.soft_issues || []);
  const queue = r.reviewed.queue || [];
  const xml = rekordbox_export?.file;
  const errors = Object.values(r.errors);
  return (
    heading(
      done
        ? errors.length
          ? "Sync stopped"
          : r.exit_code
            ? "Sync needs attention"
            : "Sync complete"
        : "Review full sync",
      done
        ? "Check the results below. Completed changes stay in place."
        : "Check the queue and destinations before running the sync.",
    ) +
    `<div class="stack">
 ${errors.map((e) => `<p class="warning">${esc(e)}</p>`).join("")}
 ${local ? `<div><b>${local.files_indexed} files scanned</b> · ${local.unreadable} unreadable</div>` : ""}
 ${
   tidal_sync
     ? `<details><summary>TIDAL · ${tidal_sync.playlists} ${tidal_sync.playlists === 1 ? "playlist" : "playlists"} · ${tidal_sync.additions} ${done ? "added" : "planned additions"}</summary>
 <div class="mirrorlist">${tidal_sync.details.map((e) => `<div class="fileline"><span>${mirrorTitle(e)}</span><b>${["preview", "verified"].includes(e.status) ? "+" + e.count : esc(e.status)}</b></div>`).join("")}</div></details>`
     : ""
 }
 ${
   download
     ? `<section class="guide"><h3>${done ? `${download.downloaded} downloaded · ${download.converted} converted` : `${queue.length} queued for Tidaler`}</h3>
 ${queue.length ? `<div class="tracklist">${queue.map((t) => `<div class="fileline">${esc(t)}</div>`).join("")}</div>` : ""}
 ${download.deferred_by_limit ? `<p>${download.deferred_by_limit} left for a later batch.</p>` : ""}
 <p>${esc(c.output_format.toUpperCase())} · ${esc(c.aiff_dir)}</p></section>`
     : ""
 }
 ${issues.map((i) => `<small class="warning">${esc(i)}</small>`).join("")}
 ${
   done
     ? `${music_apply ? `<b>${music_apply.writes_performed} changes in Music</b>` : ""}
 ${r.tell_the_person.map((t) => `<div>${esc(t)}</div>`).join("")}
 ${xml ? `<div class="guide"><b>Import into rekordbox</b><p>In Preferences → Advanced → Database → rekordbox xml, select the file below as your Imported Library. Right-click a playlist under rekordbox xml and choose Import Playlist.</p><code>${esc(xml)}</code></div>` : ""}
 ${action("step5", "Review another sync")}`
     : `<div class="guide">${active() ? `Add tracks to ${names()} in Music and move verified downloads into imported subfolders after Music copies them.` : `Write rekordbox XML, replacing any existing file at ${esc(c.rekordbox_xml)}.`}</div>
 ${action("step5", "Change sync options", "link")}`
 }</div>`
  );
}
function review() {
  if (finalResult?.stages) return fullReport(finalResult, true);
  if (preview?.stages) return fullReport(preview, false);
  const summary = (i, k, v) =>
    `<div class="review"><span>${k}</span><b>${v}</b>${action("step" + i, "Edit", "link")}</div>`;
  if (finalResult) {
    return (
      heading(
        active() ? "Music updated" : "XML exported",
        active()
          ? esc(finalResult.writes_performed) + " changes made in Music."
          : esc(finalResult.tracks) +
              " local tracks exported. " +
              esc(finalResult.missing) +
              " missing playlist entries.",
      ) +
      `<div class="guide">${active() ? "Check " + names() + " in Music. You can now open the Music library in rekordbox." : `<b>Import into rekordbox</b><p>Open Preferences → Advanced → Database → rekordbox xml → Imported Library. Select this file.</p><code>${esc(finalResult.file)}</code><p>Expand rekordbox xml, right-click a playlist and choose Import Playlist.</p>`}</div>
      <p>You can reopen the app to change settings or preview another sync.</p>`
    );
  }
  return (
    heading(
      "Review your setup",
      "Preview changes before updating your library.",
    ) +
    `<section class="guide">
 ${ready() ? `<label class="tick"><input type="checkbox" id="full" ${fullSync() ? "checked" : ""}>Full sync with Tidaler and conversion</label>` : `<b>Local files only</b> · ${action("step4", "Set up Tidaler", "link")}`}
 ${fullSync() ? (state.mirrors ? `<label class="tick"><input type="checkbox" id="includeMirrors" ${withMirrors() ? "checked" : ""}>Add missing tracks to TIDAL playlists</label>` : `<p>To include TIDAL playlists, ${action("step3", "authorize in Playlists", "link")}.</p>`) : "<p>Only matching files on this Mac will be added to your library.</p>"}
 </section>` +
    summary(
      0,
      active() ? "Music" : "rekordbox",
      Object.values(c.destinations)
        .map(
          (name) =>
            `<span class="review-folder">${icon("folder", 16)}${esc(name)}</span>`,
        )
        .join(""),
    ) +
    summary(
      1,
      "Read from",
      c.music_dirs.map(esc).join("<br>") || "No folders selected",
    ) +
    summary(
      1,
      "Finished tracks",
      esc(c.aiff_dir) + " · " + esc(c.output_format.toUpperCase()),
    ) +
    summary(1, "Originals", esc(c.originals_dir)) +
    summary(
      2,
      "Saved logins",
      [state.spotify ? "Spotify" : "", state.tidal ? "TIDAL" : ""]
        .filter(Boolean)
        .join(", ") || "Connect your accounts",
    ) +
    summary(3, "Playlists", Object.keys(c.playlists).length + " selected") +
    summary(
      4,
      "Audio files",
      audioSummary
        ? audioSummary.converted + " converted in the last batch"
        : fullSync()
          ? "Tidaler · up to " + c.download_limit + " tracks"
          : "Local files",
    ) +
    `<p></p><div class="stack">${state.foldersExist ? "" : action("create", "Create missing storage folders")}

    <div class="guide">${
      active()
        ? `<b>Prepare Music</b><p>Open Music. Under Settings → Files, turn on both organization and copying. Use File → New → Playlist Folder to create <b>${names()}</b> if needed.</p>
    ${state.confirmed ? '<span class="ok">Confirmed in Music</span>' : checked ? `<p>Found ${names()} in Music.</p>${action("confirm", "Confirm " + folderNoun())}` : action("index", "Check " + folderNoun() + " in Music")}`
        : `<b>rekordbox XML</b><p>${esc(c.rekordbox_xml)}</p>After export, select this file under Preferences → Advanced → Database → rekordbox xml.`
    }</div>
    ${
      preview?.unmatched?.length
        ? `<details class="issues"><summary>${preview.unmatched.length} recordings missing from the scan</summary>
    <div class="tracklist">${preview.unmatched.map((item) => `<div class="fileline"><span>${esc(item.title)}<small>${esc(item.artists.join(", "))}</small></span><small>${item.reason === "other_version" ? "Different version" : item.reason === "possibly_found" ? "Check file" : "No local match"}</small></div>`).join("")}</div>
    <p>Choose the missing originals in Audio files, then preview again.</p>${action("step4", "Open Audio files")}</details>`
        : ""
    }
    ${preview ? `<div class="guide"><b>${preview.found} of ${preview.total} Spotify tracks matched on disk</b><p>${preview.files} files indexed. ${preview.unreadable} unreadable. ${preview.plan ? esc(preview.plan) : "Missing tracks will be skipped."}</p></div>` : ""}
    <small>Settings are saved on this Mac. Preview updates the local index without changing playlists or audio.</small></div>`
  );
}
function notice(text = "", cls = "") {
  const el = $("#notice");
  el.textContent = text;
  el.className = cls;
  el.hidden = !text;
  if (text && el.getBoundingClientRect().bottom > innerHeight)
    el.scrollIntoView({ block: "nearest" });
}
function draw(focus = false) {
  notice();
  $("nav").innerHTML = labels
    .map(
      (label, i) =>
        `<button data-do="step${i}" aria-label="${i + 1}. ${label}" ${step === i ? 'aria-current="step"' : ""} class="${step > i ? "done" : ""}"><span class="num">${step > i ? icon("done") : i + 1}</span><span class="title">${label}</span></button>`,
    )
    .join("");
  $("#counter").textContent = "Step " + (step + 1) + " of " + labels.length;
  themeButton();
  $("#help").innerHTML = icon("help", 17) + "Setup help";
  $("#page").innerHTML = [
    library,
    storage,
    accounts,
    playlists,
    audioPage,
    review,
  ][step]();
  $("#back").className = step ? "link" : "link passive";
  $("#back").innerHTML = step
    ? icon("back") + "Back"
    : icon("lock", 16) + "Stored on this Mac";
  $("#back").disabled = !step;
  $("#next").disabled = false;
  $("#next").innerHTML =
    step === 2 && accountView === "spotify" && !state.tidal
      ? "Set up TIDAL" + icon("next", 19)
      : step < 5
        ? "Continue" + icon("next", 19)
        : finalResult
          ? "Done"
          : preview?.stages
            ? "Run full sync"
            : preview
              ? active()
                ? "Add to Music"
                : "Export XML"
              : "Preview sync";
  if (focus) {
    $("h1").focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }
}
async function api(action, body = {}) {
  let response;
  try {
    response = await fetch("/api", {
      method: "POST",
      headers: { "X-Setup": key, "Content-Type": "application/json" },
      body: JSON.stringify({ action, ...body }),
    });
  } catch {
    throw Error("Session ended. Reopen DJ Library Sync to continue.");
  }
  const result = await response.json();
  if (!response.ok) throw Error(result.error || "Couldn’t complete this step.");
  return result;
}
async function save() {
  const fresh = await api("save", { config: c, credentials: creds });
  creds = {};
  state = fresh;
  c = fresh.config;
  document.querySelectorAll("[data-key]").forEach((el) => {
    el.value = "";
    if (state.credentials[el.dataset.key])
      el.placeholder = "Saved • enter to replace";
  });
}
async function move(to) {
  if (to >= 4 || (to > step && step !== 0)) await save();
  if (step === 0 && to < 4) {
    if (!(await api("names", { destinations: c.destinations }))) return;
  }
  step = to;
  preview = finalResult = null;
  draw(true);
}
function setPath(id, v) {
  if (/^\d+$/.test(id)) {
    c.music_dirs[Number(id)] = v;
    if (!v && c.music_dirs.length === 1) c.music_dirs = [];
  } else c[id] = v;
}
function modal() {
  $("#modal").innerHTML = `<h2 id="modal-title">Setup help</h2>
  <small>DJ Library Sync v${esc(state.appVersion)}</small>
  <p>Use Spotify Premium and a TIDAL account for catalog matching. Each person creates their own developer apps. Only you approve logins.</p>
  <p>Continue from File storage saves your settings on this Mac. You can revisit any step, or skip account setup while you choose folders.</p>
  <p>Use + Add folder in Your library to organize playlists into more folders. In Music, create each playlist folder with the same name. In rekordbox, import the XML after export.</p>
  <p>Use Playlists to preview and sync TIDAL additions. In Audio files, set up Tidaler or import FLACs from Finder. Preview the queue in Review & sync. Only download music you have permission to save. ${portalLink("https://github.com/Vinay-R/DJ-Library-Sync#readme", "project guide")}</p>
  <p>${state.nativeWindow ? "Close this window or press Command + Q to quit DJ Library Sync." : "Close the local service when you’re done. It also exits after 30 minutes of inactivity."}</p>${action("quit", state.nativeWindow ? "Quit DJ Library Sync" : "Quit setup")}`;
  $("dialog").showModal();
}
document.addEventListener("input", (e) => {
  const t = e.target,
    d = t.dataset;
  if (t.id === "filter") {
    $(".tracklist").innerHTML = playlistRows(t.value);
    return;
  }
  if (!c) return;
  if (t.id === "full" || t.id === "includeMirrors") {
    if (t.id === "full") fullChoice = t.checked;
    else mirrorChoice = t.checked;
    preview = null;
    draw();
    $("#" + t.id)?.focus();
    return;
  }
  if (d.audio) {
    if (t.checked) selected.add(d.audio);
    else selected.delete(d.audio);
    $("#selectedCount").textContent = selected.size + " selected";
    return;
  }
  if (!d.list && !d.key && !d.field && !d.name && d.path === undefined) return;
  mirrorResult = null;
  if ($("#tidalPanel")) $("#tidalPanel").innerHTML = mirrors();
  audioItems = [];
  selected.clear();
  audioSummary = null;
  if (d.name) c.destinations[d.name] = t.value.trim();
  if (d.path !== undefined) setPath(d.path, t.value);
  if (d.field)
    c[d.field] =
      t.type === "number"
        ? t.valueAsNumber
        : d.field === "country_code"
          ? t.value.toUpperCase()
          : t.value;
  if (d.key) {
    if (t.value.trim()) creds[d.key] = t.value.trim();
    else delete creds[d.key];
  }
  if (d.list) {
    if (t.value) c.playlists[d.list] = t.value;
    else delete c.playlists[d.list];
    $("#count").textContent = Object.keys(c.playlists).length + " selected";
  }
  checked = null;
  notice();
});
async function perform(id, btn) {
  if (id === "theme") {
    const root = document.documentElement;
    const theme = root.dataset.theme === "dark" ? "light" : "dark";
    await api("theme", { theme });
    root.dataset.theme = theme;
    themeButton();
    return;
  }
  if (id === "help") return modal();
  if (id === "close") return $("dialog").close();
  if (id === "quit" || (id === "next" && finalResult)) {
    $("dialog").close();
    await api("quit");
    if (state.nativeWindow) return;
    sessionStorage.removeItem("setup");
    $("#page").innerHTML = heading(
      "Setup closed",
      "You can close this tab. Reopen DJ Library Sync to continue.",
    );
    for (const el of ["header", "nav", "footer"]) $(el).hidden = true;
    return;
  }
  if (
    id === "account" ||
    (id === "next" && step === 2 && accountView === "spotify" && !state.tidal)
  ) {
    accountView = id === "account" ? btn.dataset.service : "tidal";
    draw(true);
    return;
  }
  if (
    id === "next" &&
    step === 2 &&
    (!state.spotify || !state.tidal || Object.keys(creds).length)
  ) {
    if (
      !confirm(
        "Save your settings and finish connecting later? You’ll need both accounts before syncing.",
      )
    )
      return;
  }
  if (id === "back") return move(step - 1);
  if (id.startsWith("step")) return move(Number(id.at(-1)));
  if (id === "next" && step < 5) return move(step + 1);
  if (["music", "rekordbox"].includes(id)) {
    c.library = id;
    audioItems = [];
    selected.clear();
    mirrorResult = null;
    if (active() && c.output_format === "flac") c.output_format = "aiff";
    checked = null;
    document
      .querySelectorAll(".choice")
      .forEach((el) => el.setAttribute("aria-pressed", el.dataset.do === id));
    return;
  }
  if (id === "addFolder" || id === "removeFolder")
    return changeFolders(btn.dataset.for);
  if (id === "remove") {
    audioItems = [];
    selected.clear();
    mirrorResult = null;
    c.music_dirs.splice(Number(btn.dataset.for), 1);
    return draw();
  }
  if (id === "choose" || id === "add") {
    const pathChosen = (await api("choose")).path;
    if (!pathChosen) return;
    audioItems = [];
    selected.clear();
    mirrorResult = null;
    const field = btn.dataset.for;
    if (id === "add") {
      if (!c.music_dirs.includes(pathChosen)) c.music_dirs.push(pathChosen);
    } else
      setPath(
        field,
        field === "rekordbox_xml"
          ? pathChosen.replace(/\/$/, "") + "/rekordbox.xml"
          : pathChosen,
      );
    return draw();
  }
  if (id === "copy") {
    try {
      await navigator.clipboard.writeText(
        btn.dataset.url || btn.previousElementSibling.textContent,
      );
      const label = btn.textContent;
      btn.disabled = true;
      btn.textContent = "Copied";
      setTimeout(() => {
        btn.textContent = label;
        btn.disabled = false;
      }, 2200);
    } catch {
      throw Error(
        btn.dataset.url
          ? "Open this address in your browser — " + btn.dataset.url
          : "Select the redirect address and press Command + C to copy it.",
      );
    }
    return;
  }
  if (id === "toggleAudio") {
    selected = new Set(
      selected.size === audioItems.length ? [] : audioItems.map((i) => i.id),
    );
    draw();
    return;
  }
  if (id === "audioConvert" || id === "audioCopy")
    return runBatch(id === "audioConvert");
  if (["pickAudio", "pickAlbum", "findOriginals"].includes(id)) {
    await save();

    audioItems = [];
    selected.clear();
    draw();
    notice("Looking for FLAC files…", "wait");
    const res = await api(id);
    audioItems = res.items;
    selected = new Set(audioItems.filter((i) => !i.exists).map((i) => i.id));
    audioSummary = null;
    draw();
    if (audioItems.length)
      $("#selectedCount").scrollIntoView({ block: "nearest" });
    return;
  }
  if (id === "tidalPreview" || id === "tidalApply") {
    if (
      id === "tidalApply" &&
      !confirm(
        "The preview found " +
          mirrorResult.would_add +
          " missing tracks. Sync the TIDAL playlists shown? No tracks will be removed.",
      )
    )
      return;
    await save();
    notice(
      id === "tidalApply"
        ? "Adding tracks and checking TIDAL playlists…"
        : "Matching playlists and checking TIDAL for missing tracks…",
      "wait",
    );
    mirrorResult = null;
    try {
      mirrorResult = await api(id);
    } finally {
      $("#tidalPanel").innerHTML = mirrors();
    }
    notice(
      id === "tidalPreview"
        ? "Preview complete. No changes made to TIDAL."
        : "TIDAL sync finished. Check the playlist results above.",
    );
    return;
  }
  if (id === "map") {
    const url = $("#url")
      .value.trim()
      .match(
        /^(?:https:\/\/open\.spotify\.com\/(?:intl-[a-z]+\/)?playlist\/|spotify:playlist:)?([a-zA-Z0-9]{22})(?:[?#].*)?$/,
      );
    if (!url)
      throw Error("Paste a Spotify playlist link or its 22-character ID.");
    mirrorResult = null;
    c.playlists[url[1]] = $("#group").value;
    draw();
    notice("Playlist added. Continue to save it.");
    return;
  }
  if (
    id === "create" &&
    !confirm(
      "Create missing folders for finished tracks and FLAC originals? Existing files stay in place.",
    )
  )
    return;
  if (id === "next" && preview?.stages) {
    if (
      !confirm(
        "Run the reviewed sync? Confirm you have permission to download the listed tracks. " +
          (withMirrors() ? "TIDAL playlists will be updated. " : "") +
          (active()
            ? "Music will be updated and imported copies archived."
            : "The XML destination will be replaced."),
      )
    )
      return;
    notice(
      "Syncing your library. Keep the app open until the run finishes…",
      "wait",
    );
    try {
      finalResult = await api("fullApply", {
        mirrors: withMirrors(),
        confirmed: true,
      });
    } finally {
      preview = null;
      draw(true);
    }
    return;
  }
  if (id === "next" && preview) {
    if (
      !confirm(
        active()
          ? "Add the matched local tracks and playlists to the confirmed Music folders?"
          : "Write the XML file at " +
              c.rekordbox_xml +
              "? This replaces any file already there.",
      )
    )
      return;
    notice("Updating your library…", "wait");
    try {
      finalResult = await api("finish");
    } finally {
      preview = null;
      draw(true);
    }
    return;
  }
  if (
    id === "tidalerSettings" &&
    !confirm(
      "Update shared Tidaler preferences? New downloads will use lossless audio and track IDs in filenames under " +
        c.originals_dir +
        "/Tracks. Existing files stay in place.",
    )
  )
    return;
  if (id === "tidalerLogin" || id === "tidalerSettings") {
    await save();
    notice(
      id === "tidalerLogin"
        ? "Complete sign-in in the browser and Mac dialog…"
        : "Saving Tidaler preferences…",
      "wait",
    );
    state = await api(id);
    if (ready()) fullChoice = true;
    draw();
    notice(
      id === "tidalerLogin"
        ? "Tidaler sign-in verified."
        : "Tidaler settings verified.",
    );
    return;
  }
  await save();
  if (id === "next") {
    if (!state.spotify || !state.tidal)
      throw Error("Connect Spotify and TIDAL in Accounts first.");
    mirrorResult = null;
    if (!c.music_dirs.length && !state.finishedAvailable)
      throw Error("Choose an existing music folder in File storage first.");
    if (!Object.keys(c.playlists).length)
      throw Error("Choose at least one Spotify playlist in Playlists.");
    if (active() && !state.confirmed)
      throw Error("Check and confirm your selection in Music first.");
    notice(
      "Checking playlists and scanning your library. Large playlists can take several minutes…",
      "wait",
    );
    preview = fullSync()
      ? await api("fullPreview", { mirrors: withMirrors() })
      : await api("preview");
    draw(true);
    notice("Preview complete. Your playlists and files are unchanged.");
    return;
  }
  if (["spotify", "tidal", "mirrors"].includes(id)) {
    const needed =
      id === "spotify"
        ? ["SPOTIFY_CLIENT_ID"]
        : ["TIDAL_CLIENT_ID", "TIDAL_CLIENT_SECRET"];
    if (needed.some((k) => !state.credentials[k]))
      throw Error(
        "Enter your " +
          (id === "spotify"
            ? "Spotify client ID."
            : "TIDAL client ID and secret."),
      );
    notice(
      id === "tidal" && !state.tidalUser
        ? "Checking catalog access…"
        : "Approve access in your browser, then return here.",
      "wait",
    );
    mirrorResult = null;
    try {
      await api(id);
    } catch (err) {
      if (step === 2) $(".connection-help").open = true;
      throw err;
    }
    if (id === "spotify") {
      discovered = [];
      if (!state.tidal) accountView = "tidal";
    }
  } else {
    notice("Checking your settings…", "wait");
    if (id === "discover") mirrorResult = null;
    const result = await api(id);
    if (id === "discover") discovered = result;
    if (id === "index") checked = result;
  }
  state = await api("state");
  if (step === 2 && ["spotify", "tidal", "mirrors"].includes(id)) {
    draw(true);
    const status = document.createElement("p");
    status.className = "ok";
    status.setAttribute("role", "status");
    status.textContent = {
      spotify: "Spotify connected.",
      tidal: "TIDAL catalog access verified.",
      mirrors: "TIDAL playlist access verified.",
    }[id];
    $(".account-switch").after(status);
    return;
  }
  draw();
  notice(
    {
      discover: discovered.length + " playlists loaded.",
      index: "Check your selection before confirming.",
      confirm: "Confirmed in Music.",

      create: "Your storage folders are ready.",
    }[id] || "Connection verified.",
  );
}
document.addEventListener("click", async (e) => {
  const btn = e.target.closest("button[data-do]");
  if (!btn || busy) return;
  const id = btn.dataset.do;
  busy = true;
  notice();
  const block = $("#app");
  block.inert = true;
  let focusField;
  try {
    focusField = await perform(id, btn);
  } catch (err) {
    notice(err.message, "error");
  } finally {
    busy = false;
    block.inert = false;
    if (focusField instanceof HTMLInputElement) focusField.focus();
    else if (!$("dialog").open)
      (document.contains(btn) && btn.closest("#page") ? btn : $("h1"))?.focus({
        preventScroll: true,
      });
  }
});
api("state")
  .then((data) => {
    state = data;
    c = data.config;
    draw();
  })
  .catch((err) => notice(err.message, "error"));
