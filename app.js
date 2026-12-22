/* Dublin City Handball — Interactive Match Centre & UI Logic */

(() => {
  const state = {
    data: null,
    seasonId: null,
    competition: "all",
    team: "all",
    view: "all",
  };

  const els = {
    nextStrip: document.getElementById("next-fixtures-strip"),
    seasonPills: document.getElementById("season-pills"),
    filterCompetition: document.getElementById("filter-competition"),
    filterTeam: document.getElementById("filter-team"),
    viewTabs: document.getElementById("view-tabs"),
    seasonHeading: document.getElementById("season-heading"),
    seasonSummary: document.getElementById("season-summary"),
    hubContent: document.getElementById("hub-content"),
    lastUpdated: document.getElementById("last-updated-label"),
    navToggle: document.getElementById("nav-toggle"),
    navLinks: document.getElementById("nav-links"),
    toast: document.getElementById("toast"),
    footerYear: document.getElementById("footer-year"),
  };

  if (els.footerYear) {
    els.footerYear.textContent = String(new Date().getFullYear());
  }

  function escapeHtml(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatMatchDate(isoDate) {
    if (!isoDate) return "TBD";
    const [year, month, day] = isoDate.split("-").map(Number);
    const dt = new Date(Date.UTC(year, month - 1, day));
    return dt.toLocaleDateString("en-IE", {
      weekday: "short",
      day: "numeric",
      month: "short",
      year: "numeric",
      timeZone: "UTC",
    });
  }

  function formatShortDate(isoDate) {
    if (!isoDate) return "TBD";
    const [year, month, day] = isoDate.split("-").map(Number);
    const dt = new Date(Date.UTC(year, month - 1, day));
    return dt.toLocaleDateString("en-IE", {
      weekday: "short",
      day: "numeric",
      month: "short",
      timeZone: "UTC",
    });
  }

  function getOutcome(match) {
    if (match.status !== "result" || match.homeScore === null || match.awayScore === null) {
      return null;
    }
    const dchGoals = match.dchSide === "home" ? match.homeScore : match.awayScore;
    const oppGoals = match.dchSide === "home" ? match.awayScore : match.homeScore;
    if (dchGoals > oppGoals) return { code: "win", label: "Win" };
    if (dchGoals < oppGoals) return { code: "loss", label: "Loss" };
    return { code: "draw", label: "Draw" };
  }

  function showToast(message) {
    if (!els.toast) return;
    els.toast.textContent = message;
    els.toast.classList.add("visible");
    window.clearTimeout(showToast._timer);
    showToast._timer = window.setTimeout(() => {
      els.toast.classList.remove("visible");
    }, 2400);
  }

  function setupNavigation() {
    if (els.navToggle && els.navLinks) {
      els.navToggle.addEventListener("click", () => {
        const isOpen = els.navLinks.classList.toggle("open");
        els.navToggle.setAttribute("aria-expanded", String(isOpen));
      });

      els.navLinks.querySelectorAll("a").forEach((link) => {
        link.addEventListener("click", () => {
          els.navLinks.classList.remove("open");
          els.navToggle.setAttribute("aria-expanded", "false");
        });
      });
    }

    document.querySelectorAll("[data-copy]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const text = btn.getAttribute("data-copy");
        try {
          await navigator.clipboard.writeText(text);
          showToast(`Copied Eircode ${text}`);
        } catch {
          showToast(`Eircode: ${text}`);
        }
      });
    });
  }

  function renderNextFixturesStrip() {
    if (!els.nextStrip || !state.data) return;

    const allUpcoming = state.data.seasons
      .flatMap((s) => s.matches || [])
      .filter((m) => m.status === "upcoming")
      .sort((a, b) => `${a.date}T${a.time}`.localeCompare(`${b.date}T${b.time}`));

    if (allUpcoming.length === 0) {
      els.nextStrip.innerHTML =
        '<div class="next-chip">New season fixtures will appear here once announced by OHI.</div>';
      return;
    }

    // Show the earliest upcoming match for Women's and Men's (up to 2 chips)
    const picks = [];
    const nextWomen = allUpcoming.find((m) => m.team === "women");
    const nextMen = allUpcoming.find((m) => m.team === "men");
    if (nextWomen) picks.push(nextWomen);
    if (nextMen) picks.push(nextMen);
    if (picks.length === 0) picks.push(...allUpcoming.slice(0, 2));

    els.nextStrip.innerHTML = picks
      .map((m) => {
        const opponent = m.dchSide === "home" ? m.awayTeam : m.homeTeam;
        const ha = m.dchSide === "home" ? "vs" : "@";
        const teamLabel = m.team === "men" ? "Men" : "Women";
        return `
          <div class="next-chip">
            <span class="team-pill">${escapeHtml(teamLabel)}</span>
            <strong>DCH ${ha} ${escapeHtml(opponent)}</strong>
            <span class="meta">${escapeHtml(formatShortDate(m.date))} &bull; ${escapeHtml(m.time)} &bull; ${escapeHtml(m.venue)}</span>
          </div>
        `;
      })
      .join("");
  }

  function renderSeasonPills() {
    if (!els.seasonPills || !state.data) return;

    els.seasonPills.innerHTML = state.data.seasons
      .map((season) => {
        const isActive = season.id === state.seasonId;
        const currentTag = season.isCurrent ? '<span class="pill-tag">Current</span>' : "";
        return `
          <button
            class="pill-btn ${isActive ? "active" : ""}"
            type="button"
            role="tab"
            aria-selected="${isActive}"
            data-season="${escapeHtml(season.id)}"
          >
            ${escapeHtml(season.label)}${currentTag}
          </button>
        `;
      })
      .join("");

    els.seasonPills.querySelectorAll("[data-season]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.seasonId = btn.getAttribute("data-season");
        renderSeasonPills();
        renderHub();
      });
    });
  }

  function renderMatchCard(match) {
    const outcome = getOutcome(match);
    const compClass = match.competition === "celtic-cup" ? "badge-cc" : "badge-sl";
    const teamClass = match.team === "men" ? "badge-men" : "badge-women";
    const teamLabel = match.team === "men" ? "Men's Senior" : "Women's Senior";

    let scoreHtml = "";
    if (match.status === "result" && match.homeScore !== null && match.awayScore !== null) {
      const outcomeClass = outcome ? `outcome-${outcome.code}` : "";
      scoreHtml = `
        <div class="score-box ${outcomeClass}">${escapeHtml(match.homeScore)} &ndash; ${escapeHtml(match.awayScore)}</div>
        ${outcome ? `<span class="outcome-pill ${outcome.code}">DCH ${escapeHtml(outcome.label)}</span>` : ""}
      `;
    } else if (match.status === "upcoming") {
      scoreHtml = `<div class="score-box outcome-upcoming">Upcoming</div>`;
    } else {
      scoreHtml = `<div class="score-box outcome-pending">Score TBD</div>`;
    }

    return `
      <article class="match-card">
        <div class="match-date-col">
          <div>
            <div class="match-date">${escapeHtml(formatMatchDate(match.date))}</div>
            <div class="match-time">${escapeHtml(match.time || "Time TBD")}</div>
          </div>
          <div class="match-badges">
            <span class="badge ${compClass}">${escapeHtml(match.competitionLabel)}</span>
            <span class="badge ${teamClass}">${escapeHtml(teamLabel)}</span>
          </div>
        </div>

        <div class="match-teams-col">
          <div class="match-team-line ${match.dchSide === "home" ? "is-dch" : ""}">
            <span class="side-tag">H</span>
            <span>${escapeHtml(match.homeTeam)}</span>
          </div>
          <div class="match-team-line ${match.dchSide === "away" ? "is-dch" : ""}">
            <span class="side-tag">A</span>
            <span>${escapeHtml(match.awayTeam)}</span>
          </div>
        </div>

        <div class="match-score-col">
          ${scoreHtml}
        </div>

        <div class="match-venue-col">
          <span class="round">${escapeHtml(match.round || "")}</span>
          <span>${escapeHtml(match.venue || "Venue TBD")}</span>
        </div>

        ${match.note ? `<div class="match-note">${escapeHtml(match.note)}</div>` : ""}
      </article>
    `;
  }

  function renderHonours(season) {
    const honours = (season.honours || []).filter((h) => {
      if (state.competition === "senior-league" && !h.competition.toLowerCase().includes("league")) {
        return false;
      }
      if (state.competition === "celtic-cup" && !h.competition.toLowerCase().includes("celtic")) {
        return false;
      }
      if (state.team === "men" && !h.team.toLowerCase().includes("men")) return false;
      if (state.team === "women" && !h.team.toLowerCase().includes("women")) return false;
      return true;
    });

    if (honours.length === 0) return "";

    return `
      <div class="honours-grid">
        ${honours
          .map((h) => {
            const medalClass = h.medal ? `medal-${escapeHtml(h.medal)}` : "";
            return `
              <div class="honour-card ${medalClass}">
                <span class="honour-meta">${escapeHtml(h.competition)} &bull; ${escapeHtml(h.team)}</span>
                <div class="honour-placement">${escapeHtml(h.placement)}</div>
                <div class="honour-detail">${escapeHtml(h.detail)}</div>
              </div>
            `;
          })
          .join("")}
      </div>
    `;
  }

  function renderStandingsTable(title, rows) {
    if (!rows || rows.length === 0) return "";
    return `
      <div class="standings-card">
        <h4>${escapeHtml(title)}</h4>
        <div class="table-scroll">
          <table class="standings-table">
            <thead>
              <tr>
                <th>#</th>
                <th>Team</th>
                <th>P</th>
                <th>W</th>
                <th>D</th>
                <th>L</th>
                <th>GD</th>
                <th>Pts</th>
              </tr>
            </thead>
            <tbody>
              ${rows
                .map(
                  (r) => `
                <tr class="${r.isDch ? "is-dch" : ""}">
                  <td>${escapeHtml(r.pos)}</td>
                  <td>${escapeHtml(r.team)}</td>
                  <td>${escapeHtml(r.p)}</td>
                  <td>${escapeHtml(r.w)}</td>
                  <td>${escapeHtml(r.d)}</td>
                  <td>${escapeHtml(r.l)}</td>
                  <td>${escapeHtml(r.gd)}</td>
                  <td><strong>${escapeHtml(r.pts)}</strong></td>
                </tr>
              `
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;
  }

  function renderHub() {
    if (!state.data || !els.hubContent) return;

    const season = state.data.seasons.find((s) => s.id === state.seasonId) || state.data.seasons[0];
    if (!season) return;

    els.seasonHeading.textContent = `Season ${season.label}`;
    els.seasonSummary.textContent = season.summary || "";

    // Update active view tab UI
    els.viewTabs.querySelectorAll("[data-view]").forEach((tab) => {
      tab.classList.toggle("active", tab.getAttribute("data-view") === state.view);
    });

    if (state.view === "standings") {
      const honoursHtml = renderHonours(season);
      let tablesHtml = "";
      if (season.standings && state.competition !== "celtic-cup") {
        const menTable =
          state.team !== "women"
            ? renderStandingsTable(`OHI Senior League Men (${season.label})`, season.standings.men)
            : "";
        const womenTable =
          state.team !== "men"
            ? renderStandingsTable(`OHI Senior League Women (${season.label})`, season.standings.women)
            : "";
        if (menTable || womenTable) {
          tablesHtml = `<div class="standings-grid">${menTable}${womenTable}</div>`;
        }
      }

      if (!honoursHtml && !tablesHtml) {
        els.hubContent.innerHTML =
          '<div class="empty-state">No league standings or honours match the current filters for this season.</div>';
        return;
      }

      els.hubContent.innerHTML = `${honoursHtml}${tablesHtml}`;
      return;
    }

    // Filter matches
    let matches = (season.matches || []).filter((m) => {
      if (state.competition !== "all" && m.competition !== state.competition) return false;
      if (state.team !== "all" && m.team !== state.team) return false;
      if (state.view === "upcoming") return m.status === "upcoming" || m.status === "pending";
      if (state.view === "results") return m.status === "result";
      return true;
    });

    // Sort: upcoming chronologically ascending; results newest-first; all = upcoming first then results newest-first
    if (state.view === "upcoming") {
      matches.sort((a, b) => `${a.date}T${a.time}`.localeCompare(`${b.date}T${b.time}`));
    } else if (state.view === "results") {
      matches.sort((a, b) => `${b.date}T${b.time}`.localeCompare(`${a.date}T${a.time}`));
    } else {
      const upcoming = matches
        .filter((m) => m.status === "upcoming")
        .sort((a, b) => `${a.date}T${a.time}`.localeCompare(`${b.date}T${b.time}`));
      const others = matches
        .filter((m) => m.status !== "upcoming")
        .sort((a, b) => `${b.date}T${b.time}`.localeCompare(`${a.date}T${a.time}`));
      matches = [...upcoming, ...others];
    }

    const honoursHtml = state.view === "all" ? renderHonours(season) : "";

    if (matches.length === 0) {
      const msg =
        state.view === "upcoming"
          ? `No upcoming fixtures scheduled for Season ${season.label} with the selected filters.`
          : `Individual match-by-match scores were not published by OHI for this filter in Season ${season.label}. Switch to "Tables & Honours" to see season standings and medals.`;
      els.hubContent.innerHTML = `${honoursHtml}<div class="empty-state">${escapeHtml(msg)}</div>`;
      return;
    }

    els.hubContent.innerHTML = `
      ${honoursHtml}
      <div class="matches-list">
        ${matches.map(renderMatchCard).join("")}
      </div>
    `;
  }

  function setupFilters() {
    els.filterCompetition?.addEventListener("change", (e) => {
      state.competition = e.target.value;
      renderHub();
    });

    els.filterTeam?.addEventListener("change", (e) => {
      state.team = e.target.value;
      renderHub();
    });

    els.viewTabs?.querySelectorAll("[data-view]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.view = btn.getAttribute("data-view");
        renderHub();
      });
    });
  }

  async function init() {
    setupNavigation();
    setupFilters();

    try {
      const res = await fetch("data/fixtures.json", { cache: "no-cache" });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      state.data = await res.json();

      const current = state.data.seasons.find((s) => s.isCurrent) || state.data.seasons[0];
      state.seasonId = current?.id || null;

      if (els.lastUpdated && state.data.lastUpdated) {
        const dt = new Date(state.data.lastUpdated);
        const formatted = dt.toLocaleDateString("en-IE", {
          day: "numeric",
          month: "short",
          year: "numeric",
        });
        els.lastUpdated.textContent = `Last updated ${formatted}`;
      }

      renderNextFixturesStrip();
      renderSeasonPills();
      renderHub();
    } catch (err) {
      console.error("Failed to load fixtures data:", err);
      if (els.hubContent) {
        els.hubContent.innerHTML =
          '<div class="empty-state">Unable to load fixtures data right now. View live fixtures directly on Olympic Handball Ireland below.</div>';
      }
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
