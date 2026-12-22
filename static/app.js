// VeloPath: pitch page, scorebook and home page

document.addEventListener('DOMContentLoaded', () => {
    // 1. Initialize Icons
    if (window.lucide) {
        window.lucide.createIcons();
    }

    // 2. DOM Elements
    const video = document.getElementById('pitchVideo');
    const playPauseBtn = document.getElementById('playPauseBtn');
    const stepBackBtn = document.getElementById('stepBackBtn');
    const stepForwardBtn = document.getElementById('stepForwardBtn');
    const videoScrubber = document.getElementById('videoScrubber');
    const currentTimeDisplay = document.getElementById('currentTimeDisplay');
    const durationDisplay = document.getElementById('durationDisplay');
    const speedButtons = document.querySelectorAll('.speed-btn');
    const downloadBtn = document.getElementById('downloadBtn');
    const loadingOverlay = document.getElementById('loadingOverlay');
    const loadingStatusText = document.getElementById('loadingStatusText');
    const samplePitchBtn = document.getElementById('samplePitchBtn');
    const videoUploadInput = document.getElementById('videoUploadInput');
    const videoDropZone = document.getElementById('videoDropZone');
    const emptyState = document.getElementById('emptyState');
    const toggleHudBtn = document.getElementById('toggleHudBtn');

    // Telemetry Elements
    const sidePitchType = document.getElementById('sidePitchType');
    const sideCallBadge = document.getElementById('sideCallBadge');

    // On-Video Overlays
    const videoOverlayPill = document.getElementById('videoOverlayPill');
    const overlayPitchNum = document.getElementById('overlayPitchNum');
    const videoOverlayCall = document.getElementById('videoOverlayCall');
    const overlayCallText = document.getElementById('overlayCallText');

    // Strike Zone Elements
    const interactiveZoneBox = document.getElementById('interactiveZoneBox');
    const zoneCalibrationDock = document.getElementById('zoneCalibrationDock');
    const dockApplyBtn = document.getElementById('dockApplyBtn');
    const dockCancelBtn = document.getElementById('dockCancelBtn');
    const dockTapPlateBtn = document.getElementById('dockTapPlateBtn');
    const dockCallStatus = document.getElementById('dockCallStatus');
    const dockBatterHeight = document.getElementById('dockBatterHeight');
    const videoZoneToggleBtn = document.getElementById('videoZoneToggleBtn');
    const videoStage = document.getElementById('videoStage');
    const zoneZoomToggleBtn = document.getElementById('zoneZoomToggleBtn');
    const zoomControlDock = document.getElementById('zoomControlDock');
    const zoomLevelDisplay = document.getElementById('zoomLevelDisplay');
    const zoomOutBtn = document.getElementById('zoomOutBtn');
    const zoomInBtn = document.getElementById('zoomInBtn');
    const zoomResetBtn = document.getElementById('zoomResetBtn');
    const calibrateZoneSidebarBtn = document.getElementById('calibrateZoneSidebarBtn');
    const zoneWVal = document.getElementById('zoneWVal');
    const zoneHVal = document.getElementById('zoneHVal');
    const zoneXVal = document.getElementById('zoneXVal');
    const zoneYVal = document.getElementById('zoneYVal');
    const perspectiveButtons = document.querySelectorAll('.perspective-btn');

    // Settings & Selectors
    const distancePresetSelect = document.getElementById('distancePresetSelect');
    const customDistanceRow = document.getElementById('customDistanceRow');
    const customDistanceInput = document.getElementById('customDistanceInput');
    const ballTypeSelect = document.getElementById('ballTypeSelect');
    const themeChips = document.querySelectorAll('.theme-chip');
    const cleanVideoCheckbox = document.getElementById('cleanVideoCheckbox');
    const trimPitchCheckbox = document.getElementById('trimPitchCheckbox');

    const captureFpsSelect = document.getElementById('captureFpsSelect');

    // Tracking Mode Elements
    const modeBaseballBtn = document.getElementById('modeBaseballBtn');
    const modeNormalBtn = document.getElementById('modeNormalBtn');
    const modeDescriptionText = document.getElementById('modeDescriptionText');

    // Modals
    const helpModal = document.getElementById('helpModal');
    const helpModalBtn = document.getElementById('helpModalBtn');
    const closeHelpModalBtn = document.getElementById('closeHelpModalBtn');

    // View Switching & Landing Elements
    const landingView = document.getElementById('landingView');
    const studioView = document.getElementById('studioView');
    const scorebookView = document.getElementById('scorebookView');
    const viewOverviewBtn = document.getElementById('viewOverviewBtn');
    const viewStudioBtn = document.getElementById('viewStudioBtn');
    const viewScoreBtn = document.getElementById('viewScoreBtn');
    const studioToScorebookBtn = document.getElementById('studioToScorebookBtn');
    const studioMatchTitle = document.getElementById('studioMatchTitle');
    const studioMatchState = document.getElementById('studioMatchState');
    const studioMatchScore = document.getElementById('studioMatchScore');
    const landingDemoBtn = document.getElementById('landingDemoBtn');
    const landingUploadBtn = document.getElementById('landingUploadBtn');
    const landingDropZone = document.getElementById('landingDropZone');
    const landingPresetBtns = document.querySelectorAll('.landing-preset-btn');

    // Messages stay on the page: alert() blocks the video and hides what it is about
    const notice = document.getElementById('notice');
    let noticeTimer = null;
    function notify(message) {
        notice.textContent = message;
        notice.classList.remove('hidden');
        clearTimeout(noticeTimer);
        noticeTimer = setTimeout(() => notice.classList.add('hidden'), 10000);
    }
    notice.addEventListener('click', () => notice.classList.add('hidden'));

    // One button of a group is pressed
    function press(group, active) {
        group.forEach(b => b.setAttribute('aria-pressed', String(b === active)));
    }

    // State Variables
    let currentPitchData = null;
    let isZoneCalibrating = false;
    let isHudVisible = true;
    let activeGraphicStyle = 'statcast_cyan';
    let activePerspective = 'auto';
    let activeTrackingMode = 'baseball'; // 'baseball' or 'normal'

    // Active Strike Zone Geometry in native video pixels
    let strikeZone = {
        cx: 540,
        cy: 960,
        w: 180,
        h: 210
    };
    // True once the zone is real: set by the user (drag, Apply, plate taps) or calibrated by the server.
    // Until then the box is only a starting guess and must not be sent, or the server would make a call on it.
    let zoneUserSet = false;

    function setTrackingMode(mode) {
        activeTrackingMode = mode;
        const normal = mode === 'normal';
        press([modeBaseballBtn, modeNormalBtn], normal ? modeNormalBtn : modeBaseballBtn);
        modeDescriptionText.textContent = normal ? 'Follows a ball thrown in any direction. No strike zone or call.' : 'Speed, break and a strike or ball call.';
        interactiveZoneBox.classList.toggle('hidden', normal || !isZoneCalibrating);
    }

    modeBaseballBtn.addEventListener('click', () => setTrackingMode('baseball'));
    modeNormalBtn.addEventListener('click', () => setTrackingMode('normal'));

    // 2b. Pages
    const VIEWS = { overview: [landingView, viewOverviewBtn], studio: [studioView, viewStudioBtn], scorebook: [scorebookView, viewScoreBtn] };

    function switchView(name) {
        Object.entries(VIEWS).forEach(([key, [view, tab]]) => {
            view.classList.toggle('hidden', key !== name);
            if (key === name) tab.setAttribute('aria-current', 'page');
            else tab.removeAttribute('aria-current');
        });
        if (name !== 'studio') video.pause();
        window.scrollTo(0, 0);
    }

    viewOverviewBtn.addEventListener('click', () => switchView('overview'));
    viewStudioBtn.addEventListener('click', () => switchView('studio'));
    viewScoreBtn.addEventListener('click', () => switchView('scorebook'));
    studioToScorebookBtn.addEventListener('click', () => switchView('scorebook'));

    const SVG_NS = 'http://www.w3.org/2000/svg';
    function draw(svg, tag, attrs, text) {
        const el = document.createElementNS(SVG_NS, tag);
        Object.entries(attrs).forEach(([k, v]) => el.setAttribute(k, v));
        if (text) el.textContent = text;
        svg.appendChild(el);
        return el;
    }

    // Inches the ball is inside (+) or outside (-) the zone; same rule as strike_zone.py: the ball is round and
    // touching the edge is a strike. zone: centre and size in any unit, 17in wide
    const BALL_R_IN = 1.45;
    function marginInches(x, y, zone) {
        const dx = Math.abs(x - zone.cx) - zone.w / 2, dy = Math.abs(y - zone.cy) - zone.h / 2;
        const outside = Math.max(dx, dy) <= 0 ? Math.max(dx, dy) : Math.hypot(Math.max(dx, 0), Math.max(dy, 0));
        return BALL_R_IN - outside * 17 / zone.w;
    }

    // Home page example: a real flight (gravity, drag, spin) seen by a camera behind the plate, one ball per frame.
    // Inches; x to the right, y up, z from the plate toward the mound
    const EXAMPLES = {
        fastball: { mph: 92, rise: 16, side: 7, x: 4, y: 33 },
        slider: { mph: 84, rise: 2, side: -5, x: -8, y: 22 },
        curve: { mph: 76, rise: -10, side: -6, x: 3, y: 14 },
    };
    const teaserSvg = document.getElementById('teaserSvg');
    const teaserButtons = document.querySelectorAll('[data-teaser]');
    let teaserPitch = 'fastball';

    function drawExample() {
        const CAM = { y: 62, back: 175, f: 900, horizon: 96 };
        const at = (x, y, z) => {
            const s = CAM.f / (Math.max(z, -100) + CAM.back);
            return [400 + x * s, CAM.horizon + (CAM.y - y) * s, s];
        };
        const shape = (points, attrs) => draw(teaserSvg, 'polygon', { points: points.map(p => at(...p).slice(0, 2).map(v => v.toFixed(1)).join(',')).join(' '), ...attrs });
        const circle = (cz, r, attrs) => shape(Array.from({ length: 48 }, (_, i) => [r * Math.cos(i * Math.PI / 24), 0, cz + r * Math.sin(i * Math.PI / 24)]), attrs);
        const chalk = { fill: 'none', stroke: '#f4f2ec', 'stroke-width': 2, 'stroke-opacity': .75 };

        teaserSvg.replaceChildren();
        draw(teaserSvg, 'rect', { width: 800, height: 470, fill: '#1b2320' });
        draw(teaserSvg, 'rect', { y: CAM.horizon + 12, width: 800, height: 470, fill: '#2f4a35' });
        circle(0, 156, { fill: '#8a5a3c' });
        circle(709, 108, { fill: '#8a5a3c' });
        shape([[-12, 10, 709], [12, 10, 709], [12, 10, 715], [-12, 10, 715]], { fill: '#f4f2ec' });
        [-1, 1].forEach(s => shape([[s * 14.5, 0, -36], [s * 62.5, 0, -36], [s * 62.5, 0, 36], [s * 14.5, 0, 36]], chalk));
        shape([[-8.5, 0, 0], [8.5, 0, 0], [8.5, 0, -8.5], [0, 0, -17], [-8.5, 0, -8.5]], { fill: '#f4f2ec' });

        const zone = { cx: 0, cy: 28.98, w: 17, h: 19.08 };  // a 6 ft batter
        const [l, top] = at(-8.5, zone.cy + zone.h / 2, 0), [r, bottom] = at(8.5, zone.cy - zone.h / 2, 0);
        draw(teaserSvg, 'rect', { x: l, y: top, width: r - l, height: bottom - top, ...chalk, 'stroke-opacity': 1 });

        const p = EXAMPLES[teaserPitch], K = 1.54e-4, D = 660, v = p.mph * 17.6;
        const T = (Math.exp(K * D) - 1) / (K * v);
        const ax = 2 * p.side / T ** 2, ay = 2 * p.rise / T ** 2 - 386.09;
        const from = { x: -18, y: 70 };
        const vx = (p.x - from.x) / T - ax * T / 2, vy = (p.y - from.y) / T - ay * T / 2;
        const ball = (t, attrs) => {
            const [cx, cy, s] = at(from.x + vx * t + ax * t * t / 2, from.y + vy * t + ay * t * t / 2, D - Math.log(1 + K * v * t) / K);
            draw(teaserSvg, 'circle', { cx, cy, r: Math.max(1.5, BALL_R_IN * s), class: 'strobe', style: `animation-delay:${Math.round(400 + t * 1000)}ms`, ...attrs });
        };
        for (let i = 0; i / 60 < T; i++) ball(i / 60, { fill: '#f4f2ec', 'fill-opacity': .8 });
        const margin = marginInches(p.x, p.y, zone);
        ball(T, { fill: margin >= 0 ? '#4cc38a' : '#f0686c' });

        document.getElementById('teaserVelocityVal').textContent = p.mph.toFixed(1);
        document.getElementById('teaserPlateVal').textContent = (p.mph * Math.exp(-K * D)).toFixed(1);
        document.getElementById('teaserTimeVal').textContent = T.toFixed(2);
        const call = document.getElementById('teaserCallBadge');
        call.textContent = margin >= 0 ? 'Strike' : 'Ball';
        call.dataset.call = margin >= 0 ? 'strike' : 'ball';
        press(teaserButtons, [...teaserButtons].find(b => b.dataset.teaser === teaserPitch));
    }

    teaserButtons.forEach(b => b.addEventListener('click', () => { teaserPitch = b.dataset.teaser; drawExample(); }));
    document.getElementById('teaserReplayBtn').addEventListener('click', drawExample);
    drawExample();

    // Landing Hub Actions
    [landingDemoBtn, document.getElementById('emptyDemoBtn')].forEach(b => b.addEventListener('click', () => samplePitchBtn.click()));

    if (landingUploadBtn) {
        landingUploadBtn.addEventListener('click', () => {
            if (videoUploadInput) videoUploadInput.click();
        });
    }

    if (landingDropZone) {
        landingDropZone.addEventListener('click', () => {
            if (videoUploadInput) videoUploadInput.click();
        });
        ['dragenter', 'dragover'].forEach(name => {
            landingDropZone.addEventListener(name, (e) => {
                e.preventDefault();
                landingDropZone.classList.add('is-over');
            });
        });
        ['dragleave', 'drop'].forEach(name => {
            landingDropZone.addEventListener(name, (e) => {
                e.preventDefault();
                landingDropZone.classList.remove('is-over');
            });
        });
        landingDropZone.addEventListener('drop', (e) => {
            if (e.dataTransfer.files && e.dataTransfer.files[0]) {
                stageClip(e.dataTransfer.files[0]);
            }
        });
    }

    // Quick-Start Preset Buttons
    landingPresetBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            const dist = btn.getAttribute('data-preset-dist');
            const mode = btn.getAttribute('data-preset-mode');
            const ball = btn.getAttribute('data-preset-ball');

            if (dist) {
                distancePresetSelect.value = dist;
                customDistanceRow.classList.add('hidden');
            }

            if (mode) {
                setTrackingMode(mode);
            }

            ballTypeSelect.value = ball || 'auto';
            settingsChanged();

            switchView('studio');
        });
    });

    // 3. What the tracking runs on
    function showCompute(compute) {
        document.getElementById('hardwareText').textContent = !compute ? '' : compute === 'this computer' ? 'Runs on the CPU' : `Runs on ${compute}`;
    }
    fetch('/api/health').then(r => r.json()).then(h => { if (!currentPitchData) showCompute(h.compute); }).catch(() => {});

    // 4. Play / Pause & Scrubber Synchronization
    playPauseBtn.addEventListener('click', () => {
        if (video.paused || video.ended) {
            video.play();
        } else {
            video.pause();
        }
    });

    video.addEventListener('play', () => updatePlayState(true));
    video.addEventListener('pause', () => updatePlayState(false));

    function updatePlayState(isPlaying) {
        playPauseBtn.innerHTML = `<i data-lucide="${isPlaying ? 'pause' : 'play'}"></i>`;
        if (window.lucide) window.lucide.createIcons();
    }

    function syncScrubber() {
        if (!video.duration) return;
        videoScrubber.value = (video.currentTime / video.duration) * 100;
        currentTimeDisplay.textContent = `${video.currentTime.toFixed(2)}s`;
    }
    video.addEventListener('timeupdate', syncScrubber);
    video.addEventListener('play', function tick() {  // timeupdate alone fires ~4x a second and looks jerky
        syncScrubber();
        if (!video.paused && !video.ended) requestAnimationFrame(tick);
    });

    video.addEventListener('loadedmetadata', () => {
        durationDisplay.textContent = `${video.duration.toFixed(2)}s`;
        syncInteractiveBox();
    });

    videoScrubber.addEventListener('input', () => {
        if (!video.duration) return;
        video.currentTime = (videoScrubber.value / 100) * video.duration;
    });

    // 5. Frame stepping at the clip's own frame rate, landing mid-frame so rounding never repeats or skips one
    function stepFrame(delta) {
        video.pause();
        const fps = currentPitchData?.fps || 60;
        const frame = Math.floor(video.currentTime * fps + 0.01) + delta;
        video.currentTime = Math.max(0, Math.min(video.duration || 0, (frame + 0.5) / fps));
    }

    stepBackBtn.addEventListener('click', () => stepFrame(-1));
    stepForwardBtn.addEventListener('click', () => stepFrame(1));

    // 6. Playback Speed Presets
    speedButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            press(speedButtons, btn);
            video.playbackRate = parseFloat(btn.getAttribute('data-speed')) || 1.0;
        });
    });

    // 7. Mound Distance Handling
    distancePresetSelect.addEventListener('change', (e) => {
        if (e.target.value === 'custom') {
            customDistanceRow.classList.remove('hidden');
        } else {
            customDistanceRow.classList.add('hidden');
            settingsChanged();
        }
    });
    [customDistanceInput, ballTypeSelect, captureFpsSelect, cleanVideoCheckbox, trimPitchCheckbox].forEach(el => el.addEventListener('change', settingsChanged));

    // Every setting takes effect at once: on the pitch being shown, or on the next one
    function settingsChanged() {
        document.getElementById('trimDistance').textContent = `${getSelectedDistance()} ft`;
        if (currentPitchData?.trajectory?.length) applyStrikeZoneChanges();
    }

    function getSelectedDistance() {
        if (distancePresetSelect.value === 'custom') {
            return parseFloat(customDistanceInput.value) || 60.5;
        }
        return parseFloat(distancePresetSelect.value) || 60.5;
    }

    // 8. Streamline Theme Selection Chips
    themeChips.forEach(chip => {
        chip.addEventListener('click', () => {
            press(themeChips, chip);
            activeGraphicStyle = chip.getAttribute('data-theme');
            settingsChanged();
        });
    });

    // 9. Perspective Presets
    perspectiveButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            press(perspectiveButtons, btn);
            activePerspective = btn.getAttribute('data-perspective');
            applyPerspectivePreset(activePerspective);
        });
    });

    function applyPerspectivePreset(persp) {
        if (!currentPitchData?.trajectory?.length) return;  // nothing to calibrate yet; the choice is sent with the upload
        setCalibrationMode(true);  // first, so Cancel can bring the current zone back
        const vidW = currentPitchData?.video_resolution?.width || 1920;
        const vidH = currentPitchData?.video_resolution?.height || 1080;
        const isPortrait = vidH > vidW;

        let effectivePersp = persp;
        if (persp === 'auto') {
            effectivePersp = currentPitchData?.perspective || (isPortrait ? 'behind_pitcher' : 'behind_plate');
        }

        if (effectivePersp === 'broadcast') {
            strikeZone = {
                cx: Math.round(vidW * 0.558),
                cy: Math.round(vidH * 0.405),
                w: Math.round(vidW * 0.062),
                h: Math.round(vidH * 0.116),
            };
        } else if (effectivePersp === 'behind_plate' || effectivePersp === 'behind_catcher') {
            strikeZone = {
                cx: Math.round(vidW * 0.68),
                cy: Math.round(vidH * 0.58),
                w: Math.round(vidW * 0.16),
                h: Math.round(vidH * 0.22),
            };
        } else {
            // behind_pitcher
            strikeZone = {
                cx: Math.round(vidW * 0.52),
                cy: Math.round(vidH * 0.48),
                w: Math.round(vidW * 0.16),
                h: Math.round(vidH * 0.20),
            };
        }
        zoneUserSet = false;  // a preset is only a starting guess until the user drags or applies it
        updateCallState(false, true, false);
        syncInteractiveBox();
    }

    function getVideoRenderedGeometry() {
        const container = { width: videoStage.offsetWidth, height: videoStage.offsetHeight };  // layout size, zoom excluded
        const vidW = currentPitchData?.video_resolution?.width || (video.videoWidth || 1920);
        const vidH = currentPitchData?.video_resolution?.height || (video.videoHeight || 1080);
        const videoRatio = vidW / vidH;
        const containerRatio = container.width / container.height;

        let renderW, renderH, offsetX, offsetY;
        if (containerRatio > videoRatio) {
            renderH = container.height;
            renderW = renderH * videoRatio;
            offsetX = (container.width - renderW) / 2;
            offsetY = 0;
        } else {
            renderW = container.width;
            renderH = renderW / videoRatio;
            offsetX = 0;
            offsetY = (container.height - renderH) / 2;
        }
        return { renderW, renderH, offsetX, offsetY, vidW, vidH };
    }

    function syncInteractiveBox() {
        if (!interactiveZoneBox || interactiveZoneBox.classList.contains('hidden')) return;
        const geom = getVideoRenderedGeometry();
        if (!geom.renderW) return;  // the page is hidden; drawn when it is shown
        const screenX = geom.offsetX + (strikeZone.cx / geom.vidW) * geom.renderW;
        const screenY = geom.offsetY + (strikeZone.cy / geom.vidH) * geom.renderH;
        const screenW = (strikeZone.w / geom.vidW) * geom.renderW;
        const screenH = (strikeZone.h / geom.vidH) * geom.renderH;

        interactiveZoneBox.style.left = `${screenX}px`;
        interactiveZoneBox.style.top = `${screenY}px`;
        interactiveZoneBox.style.width = `${screenW}px`;
        interactiveZoneBox.style.height = `${screenH}px`;

        // Update Coordinate displays
        const pctX = Math.round((strikeZone.cx / geom.vidW) * 100);
        const pctY = Math.round((strikeZone.cy / geom.vidH) * 100);
        zoneXVal.textContent = `${pctX}%`;
        zoneYVal.textContent = `${pctY}%`;
        zoneWVal.textContent = `${Math.round(strikeZone.w)}`;
        zoneHVal.textContent = `${Math.round(strikeZone.h)}`;

        checkLiveStrikeCall();
    }

    function checkLiveStrikeCall() {
        if (!currentPitchData?.plate_crossing || !zoneUserSet) return;  // no live call on a guessed box
        const { x, y } = currentPitchData.plate_crossing;
        updateCallState(marginInches(x, y, strikeZone) >= 0);
    }

    const CALLS = { strike: 'Strike', ball: 'Ball', unset: 'No zone yet', missing: 'Ball not found', tracked: 'Ball tracked', none: '' };

    function updateCallState(isStrike, pitchDetected = true, zoneCalibrated = true) {
        const normal = activeTrackingMode === 'normal' || currentPitchData?.mode === 'normal';
        setCall(!pitchDetected ? 'missing' : normal ? 'tracked' : !zoneCalibrated ? 'unset' : isStrike ? 'strike' : 'ball');
    }

    function setCall(call) {
        [sideCallBadge, dockCallStatus, overlayCallText].forEach(el => {
            el.textContent = CALLS[call];
            el.dataset.call = call;
        });
        interactiveZoneBox.classList.toggle('is-strike', call === 'strike');
        interactiveZoneBox.classList.toggle('is-ball', call === 'ball');
        drawZonePlot(call);
    }

    // Where the ball crossed, to scale (inches), as the camera sees it
    const zonePlot = document.getElementById('zonePlot');
    const zoneResultText = document.getElementById('zoneResultText');

    function drawZonePlot(call) {
        const called = call === 'strike' || call === 'ball';
        const h = called ? clamp(strikeZone.h * 17 / strikeZone.w, 8, 28) : 19;
        zonePlot.replaceChildren();
        draw(zonePlot, 'rect', { class: 'zone', x: -8.5, y: -h / 2, width: 17, height: h });
        [-1, 1].forEach(s => {
            draw(zonePlot, 'line', { class: 'thirds', x1: s * 17 / 6, x2: s * 17 / 6, y1: -h / 2, y2: h / 2 });
            draw(zonePlot, 'line', { class: 'thirds', x1: -8.5, x2: 8.5, y1: s * h / 6, y2: s * h / 6 });
        });
        draw(zonePlot, 'polygon', { class: 'plate', points: '-8.5,16.5 8.5,16.5 8.5,17.2 0,18.6 -8.5,17.2' });
        if (called) {
            const { x, y } = currentPitchData.plate_crossing, s = 17 / strikeZone.w;
            const bx = clamp((x - strikeZone.cx) * s, -18, 18), by = clamp((y - strikeZone.cy) * s, -15, 15);
            draw(zonePlot, 'circle', { class: 'ball', cx: bx, cy: by, r: BALL_R_IN, 'data-call': call });
            const margin = Math.abs(marginInches(x, y, strikeZone));
            zoneResultText.textContent = `${CALLS[call]} by ${margin.toFixed(1)} in${margin < 1 ? '. Too close to be sure from video' : ''}`;
        } else {
            zoneResultText.textContent = {
                unset: 'Set the strike zone to get a strike or ball call.',
                missing: 'Mark a shorter part around the pitch, or check the ball and distance in Setup.',
                tracked: 'Any throw has no strike zone. Choose Pitches in Setup to get a call.',
            }[call] || 'The call appears here after a pitch is tracked.';
        }
    }

    // 11. Calibration Mode Toggle (Non-Obtrusive)
    let zoneBeforeEdit = null;  // what Cancel / Esc goes back to

    function setCalibrationMode(calibrating) {
        if (calibrating && !isZoneCalibrating) zoneBeforeEdit = { zone: { ...strikeZone }, userSet: zoneUserSet, batterHeight };
        if (!calibrating) setTaps(null);
        isZoneCalibrating = calibrating;
        interactiveZoneBox.classList.toggle('hidden', !calibrating);
        zoneCalibrationDock.classList.toggle('hidden', !calibrating);
        videoZoneToggleBtn.setAttribute('aria-pressed', String(calibrating));
        if (calibrating) {
            video.pause();
            syncInteractiveBox();
        }
        // the clean video while setting the zone: the saved one has the old zone and the ball's path drawn over the plate
        if (calibrating && sourceUrl && renderedUrl && !trimPitchCheckbox.checked) showVideo(sourceUrl);
        else if (!calibrating && video.src === sourceUrl) showVideo(renderedUrl);
    }

    let sourceUrl = null, renderedUrl = null;  // the user's own clip (object URL) and the server's rendered one

    function showVideo(url) {  // the same moment, in the other file
        if (!url || video.src === url) return;
        const at = video.currentTime;
        video.src = url;
        updatePlayState(false);  // a new source drops the pending pause event
        video.addEventListener('loadedmetadata', () => { if (video.src === url) video.currentTime = at; }, { once: true });
    }

    video.addEventListener('error', () => {  // the browser can't play the phone's format: stay with the rendered video
        if (sourceUrl && video.src === sourceUrl) {
            sourceUrl = null;
            showVideo(renderedUrl);
        }
    });

    videoZoneToggleBtn.addEventListener('click', () => setCalibrationMode(!isZoneCalibrating));
    calibrateZoneSidebarBtn.addEventListener('click', () => setCalibrationMode(!isZoneCalibrating));
    dockCancelBtn.addEventListener('click', cancelCalibration);

    function cancelCalibration() {
        if (!isZoneCalibrating) return;
        strikeZone = zoneBeforeEdit.zone;
        zoneUserSet = zoneBeforeEdit.userSet;
        dockBatterHeight.value = batterHeight = zoneBeforeEdit.batterHeight;
        syncInteractiveBox();
        if (currentPitchData) showServerCall(currentPitchData);
        setCalibrationMode(false);
    }

    function showServerCall(data) {
        updateCallState(data.is_strike, data.pitch_detected ?? Boolean(data.trajectory?.length), data.zone_calibrated !== false);
    }

    // 12. Move / resize the zone. Pointer events cover mouse, touch and pen, and capture keeps a drag alive off the video
    const MIN_ZONE_PX = 10;
    const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
    let zoneDrag = null;  // {handle, x, y, start} while the pointer is down

    function setZone(z, userSet = true) {
        const { vidW, vidH } = getVideoRenderedGeometry();
        const w = clamp(z.w, MIN_ZONE_PX, vidW);
        const h = clamp(z.h, MIN_ZONE_PX, vidH);
        strikeZone = { w, h, cx: clamp(z.cx, w / 2, vidW - w / 2), cy: clamp(z.cy, h / 2, vidH - h / 2) };
        zoneUserSet = userSet;
        syncInteractiveBox();
    }

    interactiveZoneBox.addEventListener('pointerdown', (e) => {
        if (e.button !== 0) return;
        zoneDrag = { handle: e.target.dataset.handle || '', x: e.clientX, y: e.clientY, start: { ...strikeZone } };
        interactiveZoneBox.setPointerCapture(e.pointerId);
        document.activeElement?.blur();  // arrow keys nudge the zone from here on
        e.preventDefault();
        e.stopPropagation();  // or the video would pan underneath while zoomed
    });

    interactiveZoneBox.addEventListener('pointermove', (e) => {
        if (!zoneDrag) return;
        const { vidW, vidH, renderW, renderH } = getVideoRenderedGeometry();
        const dx = (e.clientX - zoneDrag.x) * vidW / renderW / currentZoom;
        const dy = (e.clientY - zoneDrag.y) * vidH / renderH / currentZoom;
        const { handle, start: s } = zoneDrag;
        if (!handle) {
            setZone({ ...s, cx: s.cx + dx, cy: s.cy + dy });
            return;
        }
        // a corner follows the pointer; the opposite corner stays where it is
        let left = s.cx - s.w / 2, right = s.cx + s.w / 2, top = s.cy - s.h / 2, bottom = s.cy + s.h / 2;
        if (handle.includes('w')) left = clamp(left + dx, 0, right - MIN_ZONE_PX);
        else right = clamp(right + dx, left + MIN_ZONE_PX, vidW);
        if (handle.includes('n')) top = clamp(top + dy, 0, bottom - MIN_ZONE_PX);
        else bottom = clamp(bottom + dy, top + MIN_ZONE_PX, vidH);
        setZone({ cx: (left + right) / 2, cy: (top + bottom) / 2, w: right - left, h: bottom - top });
    });

    ['pointerup', 'pointercancel'].forEach(name => interactiveZoneBox.addEventListener(name, () => { zoneDrag = null; }));

    // Batter height moves the zone's top and bottom (53.5% / 27% of height) above the same plate
    let batterHeight = 72;
    dockBatterHeight.addEventListener('change', () => {
        const h = clamp(Number(dockBatterHeight.value) || 72, 36, 96);
        const ppi = strikeZone.w / 17;
        const plateY = strikeZone.cy + strikeZone.h / 2 + 0.27 * batterHeight * ppi;
        const zoneH = 0.265 * h * ppi;
        dockBatterHeight.value = batterHeight = h;
        setZone({ ...strikeZone, h: zoneH, cy: plateY - 0.27 * h * ppi - zoneH / 2 }, zoneUserSet);
    });

    new ResizeObserver(() => { applyZoom(currentZoom, false); syncInteractiveBox(); drawTapMarkers(); }).observe(videoDropZone);

    // 13. Zoom & pan. The stage maps point p to pan + p * zoom, so any point can be held still while zooming
    let currentZoom = 1.0;
    let panX = 0;
    let panY = 0;
    let panStart = null;  // {x, y, panX, panY} while dragging the zoomed video
    let pointerMoved = false;  // the last press was a drag, so the click it ends with is not a plate tap

    function applyZoom(zoom, smooth = true, at = null) {
        const w = videoStage.offsetWidth, h = videoStage.offsetHeight;
        const next = zoom <= 1.01 ? 1 : Math.min(4.5, zoom);
        const { x, y } = at || { x: w / 2, y: h / 2 };
        panX = clamp(x - (x - panX) * next / currentZoom, w - w * next, 0);
        panY = clamp(y - (y - panY) * next / currentZoom, h - h * next, 0);
        currentZoom = next;
        const zoomed = next > 1;

        videoStage.style.transition = smooth ? 'transform 0.25s cubic-bezier(0.22, 1, 0.36, 1)' : 'none';
        videoStage.style.transformOrigin = '0 0';
        videoStage.style.transform = `translate(${panX}px, ${panY}px) scale(${next})`;
        videoStage.style.setProperty('--zoom', next);  // zone border and handles keep their on-screen size
        videoDropZone.style.touchAction = zoomed ? 'none' : '';
        videoDropZone.style.cursor = zoomed ? 'grab' : 'default';
        zoomControlDock.classList.toggle('hidden', !zoomed);
        zoomLevelDisplay.textContent = `${next.toFixed(1)}x`;
        zoneZoomToggleBtn.setAttribute('aria-pressed', String(zoomed));
    }

    function toggleZoneZoom() {
        if (currentZoom > 1) {
            applyZoom(1);
            return;
        }
        const g = getVideoRenderedGeometry();
        currentZoom = 2.5;  // centre the zone; applyZoom keeps the video covering the viewport
        panX = videoStage.offsetWidth / 2 - (g.offsetX + strikeZone.cx / g.vidW * g.renderW) * currentZoom;
        panY = videoStage.offsetHeight / 2 - (g.offsetY + strikeZone.cy / g.vidH * g.renderH) * currentZoom;
        applyZoom(currentZoom);
    }

    if (zoneZoomToggleBtn) zoneZoomToggleBtn.addEventListener('click', toggleZoneZoom);
    if (zoomInBtn) zoomInBtn.addEventListener('click', () => applyZoom(currentZoom + 0.5));
    if (zoomOutBtn) zoomOutBtn.addEventListener('click', () => applyZoom(currentZoom - 0.5));
    if (zoomResetBtn) zoomResetBtn.addEventListener('click', () => applyZoom(1));

    // Wheel zooms at the cursor while calibrating, zoomed in, or with Ctrl; otherwise the page scrolls as usual
    videoDropZone.addEventListener('wheel', (e) => {
        const zoomIn = e.deltaY < 0;
        if (!e.ctrlKey && currentZoom === 1 && !(isZoneCalibrating && zoomIn)) return;
        e.preventDefault();
        const r = videoDropZone.getBoundingClientRect();
        applyZoom(currentZoom * (zoomIn ? 1.15 : 1 / 1.15), false, { x: e.clientX - r.left, y: e.clientY - r.top });
    }, { passive: false });

    const onVideoControl = (e) => e.target.closest('button, input, label, #zoomControlDock, #zoneCalibrationDock, #trimDock');

    videoDropZone.addEventListener('dblclick', (e) => {
        if (plateTaps !== null || onVideoControl(e) || e.target.closest('#interactiveZoneBox')) return;
        toggleZoneZoom();
    });

    videoDropZone.addEventListener('pointerdown', (e) => {
        pointerMoved = false;
        if (currentZoom === 1 || e.button !== 0 || onVideoControl(e)) return;
        panStart = { x: e.clientX, y: e.clientY, panX, panY };
        videoDropZone.style.cursor = 'grabbing';
    });

    window.addEventListener('pointermove', (e) => {
        if (!panStart) return;
        const dx = e.clientX - panStart.x, dy = e.clientY - panStart.y;
        if (Math.hypot(dx, dy) > 4) pointerMoved = true;
        if (!pointerMoved) return;
        panX = panStart.panX + dx;
        panY = panStart.panY + dy;
        applyZoom(currentZoom, false);
    });

    ['pointerup', 'pointercancel'].forEach(name => window.addEventListener(name, () => {
        if (panStart) videoDropZone.style.cursor = 'grab';
        panStart = null;
    }));

    // 13b. Speed and call shown over the video
    function showLabels() {
        const show = isHudVisible && Boolean(currentPitchData);
        [videoOverlayPill, videoOverlayCall].forEach(el => el.classList.toggle('is-off', !show));
        toggleHudBtn.setAttribute('aria-pressed', String(isHudVisible));
    }
    toggleHudBtn.addEventListener('click', () => { isHudVisible = !isHudVisible; showLabels(); });

    // 14. Update UI with Telemetry Results
    function updateTelemetry(data) {
        currentPitchData = data;

        // Dismiss empty state
        if (emptyState) emptyState.classList.add('hidden');

        const pitchDetected = data.pitch_detected ?? Boolean(data.trajectory?.length);
        const put = (id, value) => { document.getElementById(id).textContent = pitchDetected ? value : '--'; };
        const is3d = data.measurement === '3d';
        const realFps = data.capture_fps || data.fps || 30;
        const plateMph = data.plate_velocity_mph || data.velocity_mph;

        put('heroVelocityVal', data.velocity_mph.toFixed(1));
        put('heroVelocityKmh', (data.velocity_kmh || data.velocity_mph * 1.60934).toFixed(1));
        put('plateVelocityVal', plateMph.toFixed(1));
        put('flightTimeVal', Math.round(data.flight_time_ms));
        document.getElementById('heroVelocityPm').textContent = pitchDetected && data.velocity_pm_mph ? `± ${data.velocity_pm_mph.toFixed(1)}` : '';
        const speedHint = document.getElementById('speedHint');
        speedHint.textContent = `Timed in whole frames at ${Math.round(realFps)} fps. Film at 60 fps or more for a closer figure.`;
        speedHint.classList.toggle('hidden', !pitchDetected || realFps >= 59);

        // How it was worked out
        const timeSec = data.flight_time_ms / 1000;
        const distFt = getSelectedDistance();
        const flightFt = data.effective_distance_ft || distFt;  // the ball is let go in front of the mound
        put('proofTimeStr', is3d ? `${timeSec.toFixed(3)} s to the plate` : `${data.elapsed_frames} frames at ${realFps.toFixed(0)} fps = ${timeSec.toFixed(3)} s`);
        put('proofDistStr', `${flightFt.toFixed(1)} ft in the air (${distFt.toFixed(1)} ft less the pitcher's stride)`);
        const avgMph = flightFt / timeSec * 0.6818;
        put('proofFormulaStr', is3d ? '3D fit through the plate and mound taps'
            : `${avgMph.toFixed(1)} mph average, ${data.velocity_mph.toFixed(1)} at release after adding back air drag`);
        put('dragLossPct', `${(data.velocity_mph - plateMph).toFixed(1)} mph`);
        if (data.compute) showCompute(data.compute);

        // Break in inches needs a real scale: unknown until the zone is set
        const brk = (v, plus, minus) => data.zone_calibrated === false ? 'Needs the zone' : `${Math.abs(v).toFixed(1)} in ${v >= 0 ? plus : minus}`;
        put('vertBreakVal', is3d ? brk(data.vert_break_in, 'rise', 'drop') : brk(data.vert_break_in, 'down', 'up'));
        put('horzBreakVal', is3d ? brk(data.horz_break_in, 'to the right', 'to the left') : brk(data.horz_break_in, 'right', 'left'));
        const label = (id, text, title) => { const el = document.getElementById(id); el.textContent = text; el.title = title; };
        label('vertBreakLabel', is3d ? 'Vertical break, spin only' : 'Vertical bend, estimate',
              is3d ? 'Movement from spin, with gravity taken out' : 'How far the path bends on screen. Tap the plate and the mound for a 3D measurement');
        label('horzBreakLabel', is3d ? 'Sideways break' : 'Sideways bend, estimate',
              is3d ? "Movement from spin, seen from behind the plate" : 'How far the path bends on screen. Tap the plate and the mound for a 3D measurement');
        const isNormal = activeTrackingMode === 'normal' || data.mode === 'normal';
        sidePitchType.textContent = !pitchDetected ? '--' : is3d ? data.pitch_tag : isNormal ? 'Any throw' : 'Needs plate and mound taps';

        if (data.mode) {
            setTrackingMode(data.mode);
        }

        overlayPitchNum.textContent = isNormal ? 'Throw' : `Pitch ${data.pitch_number || 1}`;
        put('overlayVelocityVal', data.velocity_mph.toFixed(1));
        showLabels();

        // Call State
        showServerCall(data);
        zoneUserSet = data.zone_calibrated === true;

        // Synchronize Strike Zone
        if (data.strike_zone && data.show_strike_zone !== false && activeTrackingMode !== 'normal') {
            const cx = (data.strike_zone.x_min + data.strike_zone.x_max) / 2.0;
            const cy = (data.strike_zone.y_min + data.strike_zone.y_max) / 2.0;
            const w = data.strike_zone.x_max - data.strike_zone.x_min;
            const h = data.strike_zone.y_max - data.strike_zone.y_min;
            strikeZone = { cx, cy, w, h };
            syncInteractiveBox();
        } else {
            setCalibrationMode(false);
        }

        // Switch video source to rendered result
        if (data.video_url) {
            renderedUrl = new URL(`${data.video_url}?t=${Date.now()}`, location.href).href;
            video.src = renderedUrl;
            downloadBtn.href = data.video_url;
            downloadBtn.classList.remove('hidden');
            video.load();
            video.play().catch(() => {});
        }

        // Score confirm bar feed (Phase C)
        if (typeof scoreOfferConfirm === 'function') {
            scoreOfferConfirm(data);
        }
    }

    // 15. Fast Re-Render (~1s) on Strike Zone or Visual Change
    let rerendering = false, rerenderAgain = false;

    // FastAPI sends a string for our own errors and a list for validation errors
    async function apiError(res, fallback) {
        const { detail } = await res.json().catch(() => ({}));
        return new Error(Array.isArray(detail) ? detail.map(d => d.msg || JSON.stringify(d)).join(', ') : detail || fallback);
    }

    async function applyStrikeZoneChanges() {
        if (rerendering) {  // e.g. theme clicked mid-render: run once more with the latest settings
            rerenderAgain = true;
            return;
        }
        if (!currentPitchData?.trajectory?.length) {
            notify('Track a pitch first, then set its strike zone.');
            return;
        }

        rerendering = true;
        loadingOverlay.classList.remove('hidden');
        loadingStatusText.textContent = 'Updating the video';

        const ballType = ballTypeSelect?.value || 'auto';
        const trimPitch = trimPitchCheckbox?.checked ?? false;
        const hudStyle = cleanVideoCheckbox?.checked ? 'none' : 'minimal_badge';

        const payload = {
            video_id: currentPitchData.video_id || 'sample',
            trajectory: currentPitchData.trajectory,
            distance_ft: getSelectedDistance(),
            custom_strike_zone: zoneUserSet ? {
                x_min: strikeZone.cx - (strikeZone.w / 2.0),
                y_min: strikeZone.cy - (strikeZone.h / 2.0),
                x_max: strikeZone.cx + (strikeZone.w / 2.0),
                y_max: strikeZone.cy + (strikeZone.h / 2.0),
            } : null,
            graphic_style: activeGraphicStyle,
            ball_type: ballType,
            // 'auto' was resolved while tracking; 'normal' there would override the mode chosen now
            perspective: activePerspective !== 'auto' || currentPitchData.perspective === 'normal' ? activePerspective : currentPitchData.perspective,
            pitch_number: currentPitchData.pitch_number || 1,
            trim_to_pitch: trimPitch,
            hud_style: hudStyle,
            mode: activeTrackingMode,
            batter_height_in: batterHeight,
            capture_fps: Number(captureFpsSelect.value) || null,
            ...(calibrationTaps || {}),
        };

        try {
            const res = await fetch('/api/rerender', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });

            if (!res.ok) throw await apiError(res, 'Re-render failed');

            const data = await res.json();
            updateTelemetry(data);
            setCalibrationMode(false);
        } catch (err) {
            notify(`The video could not be updated. ${err.message}`);
        } finally {
            rerendering = false;
            loadingOverlay.classList.add('hidden');
        }
        if (rerenderAgain) {
            rerenderAgain = false;
            applyStrikeZoneChanges();
        }
    }

    // Save = "this box is my zone"; other settings re-render without claiming a zone
    dockApplyBtn.addEventListener('click', () => { zoneUserSet = true; applyStrikeZoneChanges(); });

    // 15b. Calibration taps on a paused frame: plate front corners (17in) -> real zone;
    // + rubber ends (a known distance away) -> 3D speed and break. Remembered for later re-renders of this clip.
    let plateTaps = null;  // null = not tapping; else points collected so far, in rendered-video pixels
    let calibrationTaps = null;  // {plate_corners, rubber_corners?} sent with every re-render once set
    const TAP_STEPS = ['Tap the left front corner of home plate', 'Tap the right front corner of home plate',
                       'Now the mound: tap the left end of the pitching rubber, for 3D speed and break', 'Tap the right end of the pitching rubber'];
    const dockHint = document.getElementById('dockHint');

    function clientToVideoPx(e) {
        const r = video.getBoundingClientRect();  // includes the zoom transform; video is object-fit: contain
        const { vidW, vidH } = getVideoRenderedGeometry();
        const s = Math.min(r.width / vidW, r.height / vidH);
        const x = (e.clientX - (r.left + (r.width - vidW * s) / 2)) / s;
        const y = (e.clientY - (r.top + (r.height - vidH * s) / 2)) / s;
        return (x >= 0 && x <= vidW && y >= 0 && y <= vidH) ? [x, y] : null;
    }

    function drawTapMarkers() {
        videoStage.querySelectorAll('.tap-marker').forEach(m => m.remove());
        const g = getVideoRenderedGeometry();
        (plateTaps || []).forEach(([x, y]) => {
            const m = document.createElement('div');
            m.className = 'tap-marker';
            m.style.left = `${g.offsetX + x / g.vidW * g.renderW}px`;
            m.style.top = `${g.offsetY + y / g.vidH * g.renderH}px`;
            videoStage.appendChild(m);
        });
    }

    // null ends tapping. While tapping, the zone box is hidden (it covers the plate) and each tap leaves a mark
    function setTaps(taps) {
        plateTaps = taps;
        videoDropZone.classList.toggle('is-tapping', taps !== null);
        dockHint.textContent = taps === null ? 'Tap home plate for the exact size, or drag the box and its corners. Scroll to zoom in.' : TAP_STEPS[taps.length];
        dockTapPlateBtn.textContent = taps === null ? 'Tap home plate' : taps.length < 2 ? 'Start again' : 'Skip the mound';
        drawTapMarkers();
    }

    function finishTaps(t) {
        setTaps(null);
        calibrationTaps = { plate_corners: t.slice(0, 2), ...(t.length === 4 ? { rubber_corners: t.slice(2, 4) } : {}) };
        zoneUserSet = false;  // the fresh plate taps define the zone (a hand-dragged box would win otherwise)
        applyStrikeZoneChanges();
    }

    dockTapPlateBtn.addEventListener('click', () => {
        if (plateTaps?.length >= 2) {  // during the rubber taps: skip them (zone only, no 3D)
            finishTaps(plateTaps.slice(0, 2));
            return;
        }
        video.pause();
        setTaps([]);
    });

    videoDropZone.addEventListener('click', (e) => {
        if (plateTaps === null || pointerMoved || onVideoControl(e)) return;
        const pt = clientToVideoPx(e);
        const last = plateTaps[plateTaps.length - 1];
        if (!pt || (last && Math.hypot(pt[0] - last[0], pt[1] - last[1]) < 3)) return;  // outside, or a double click
        const taps = [...plateTaps, pt];
        if (taps.length === 4) finishTaps(taps);
        else setTaps(taps);
    });

    // 16. Upload & Process Video Workflow
    // Live progress while /api/process runs: elapsed ticks locally, stage/percent polled from the server
    function startProgress(jobId) {
        const bar = document.getElementById('loadingBar');
        const timer = document.getElementById('loadingTimer');
        document.getElementById('loadingProgress').classList.remove('hidden');
        const t0 = performance.now();
        let pct = 0;
        const fmt = (s) => s >= 60 ? `${Math.floor(s / 60)}m ${String(Math.floor(s % 60)).padStart(2, '0')}s` : `${s.toFixed(1)}s`;
        const tick = setInterval(() => {
            const elapsed = (performance.now() - t0) / 1000;
            const eta = pct >= 5 && pct < 100 ? `, about ${fmt(elapsed * (100 - pct) / pct)} left` : '';
            timer.textContent = `${pct}%, ${fmt(elapsed)}${eta}`;
        }, 200);
        const poll = setInterval(async () => {
            try {
                const res = await fetch(`/api/progress/${jobId}`);
                if (!res.ok) return;
                const p = await res.json();
                pct = p.pct;
                bar.style.setProperty('--done', pct / 100);
                loadingStatusText.textContent = p.stage;
            } catch (e) { /* server busy; next poll */ }
        }, 1000);
        return () => {
            clearInterval(tick);
            clearInterval(poll);
            bar.style.setProperty('--done', 0);
            timer.textContent = '';
            document.getElementById('loadingProgress').classList.add('hidden');
        };
    }

    let pitchCount = 0;

    // Resolves to true once the clip has been processed
    async function uploadAndProcessVideo(file, pitchWindow = null, zone = null) {
        loadingOverlay.classList.remove('hidden');
        loadingStatusText.textContent = 'Sending the video';
        const jobId = Array.from(crypto.getRandomValues(new Uint8Array(8)), (b) => b.toString(16).padStart(2, '0')).join('');
        const stopProgress = startProgress(jobId);

        const formData = new FormData();
        const ext = (file && file.name) ? file.name.split('.').pop().toLowerCase().replace(/[^a-z0-9]/g, '') : 'mp4';
        const safeName = `pitch_upload.${ext || 'mp4'}`;
        formData.append('file', file, safeName);
        formData.append('distance_ft', getSelectedDistance());
        formData.append('pitch_number', pitchCount + 1);
        formData.append('graphic_style', activeGraphicStyle);
        formData.append('ball_type', ballTypeSelect?.value || 'auto');
        formData.append('perspective', activePerspective);
        formData.append('trim_to_pitch', trimPitchCheckbox?.checked ?? false);
        formData.append('hud_style', cleanVideoCheckbox?.checked ? 'none' : 'minimal_badge');
        formData.append('mode', activeTrackingMode);
        formData.append('job_id', jobId);
        if (captureFpsSelect.value) formData.append('capture_fps', captureFpsSelect.value);
        if (pitchWindow) {
            formData.append('start_s', pitchWindow.start);
            formData.append('end_s', pitchWindow.end);
        }

        if (zone) formData.append('custom_strike_zone', JSON.stringify(zone));

        try {
            const response = await fetch('/api/process', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) throw await apiError(response, 'Video processing failed');

            const data = await response.json();
            pitchCount++;
            updateTelemetry(data);
            const took = document.getElementById('processingTimeVal');
            if (took && data.processing_time_s != null) took.textContent = `Tracked in ${data.processing_time_s.toFixed(1)} s`;
            return true;
        } catch (error) {
            notify(`The pitch could not be tracked. ${error.message}`);
            return false;
        } finally {
            stopProgress();
            loadingOverlay.classList.add('hidden');
        }
    }

    // 16b. Pitch window: preview the chosen clip, mark start/end around the pitch, then process only that.
    // Tracking cost scales with frames searched, so a 1.5s window on a 5s clip is ~3x faster.
    const trimDock = document.getElementById('trimDock');
    let pendingClip = null;  // {file, url, start, end}
    let keptZone = null;  // last calibrated zone as fractions of the frame, for the next clip from the same camera
    const keepZoneLabel = document.getElementById('keepZoneLabel');
    const keepZoneCheckbox = document.getElementById('keepZoneCheckbox');

    function stageClip(file) {
        if (!loadingOverlay.classList.contains('hidden')) {
            notify('Please wait for the current clip to finish.');
            return;
        }
        switchView('studio');
        setCalibrationMode(false);
        applyZoom(1, false);
        if (currentPitchData && zoneUserSet) {
            const { width, height } = currentPitchData.video_resolution;
            keptZone = { cx: strikeZone.cx / width, cy: strikeZone.cy / height, w: strikeZone.w / width, h: strikeZone.h / height, ratio: width / height };
        }
        renderedUrl = null;
        downloadBtn.classList.add('hidden');
        if (sourceUrl) URL.revokeObjectURL(sourceUrl);
        sourceUrl = null;
        currentPitchData = null;  // the last pitch's size, frame rate and zone don't apply to this clip
        zoneUserSet = false;
        keepZoneLabel.classList.add('hidden');  // offered again once the new clip's shape is known to match
        if (pendingClip) URL.revokeObjectURL(pendingClip.url);
        pendingClip = { file, url: URL.createObjectURL(file), start: 0, end: null };
        calibrationTaps = null;  // taps belong to the previous clip's camera
        if (emptyState) emptyState.classList.add('hidden');
        showLabels();
        setCall('none');
        video.src = pendingClip.url;
        video.load();
        document.getElementById('trimStartVal').textContent = '0.00s';
        document.getElementById('trimEndVal').textContent = '--';
        trimDock.classList.remove('hidden');
    }

    function processStaged(useWindow) {
        if (!pendingClip) return;
        const clip = pendingClip;
        const end = clip.end ?? video.duration;
        if (!Number.isFinite(end)) useWindow = false;  // the browser can't preview this format; the server still can
        const z = keepZoneCheckbox.checked && !keepZoneLabel.classList.contains('hidden') ? keptZone : null;
        const zone = z && {  // /api/process works in source pixels
            x_min: (z.cx - z.w / 2) * video.videoWidth, x_max: (z.cx + z.w / 2) * video.videoWidth,
            y_min: (z.cy - z.h / 2) * video.videoHeight, y_max: (z.cy + z.h / 2) * video.videoHeight,
        };
        if (useWindow && !(end > clip.start)) {
            notify('The end has to be after the start.');
            return;
        }
        trimDock.classList.add('hidden');
        pendingClip = null;
        uploadAndProcessVideo(clip.file, useWindow ? { start: clip.start, end } : null, zone).then(ok => {
            if (ok) {
                sourceUrl = clip.url;
                return;
            }
            URL.revokeObjectURL(clip.url);
            stageClip(clip.file);  // failed: ready to try again without choosing the file again
        });
    }

    video.addEventListener('loadedmetadata', () => {
        if (video.videoWidth) videoDropZone.style.setProperty('--ar', `${video.videoWidth} / ${video.videoHeight}`);  // upright phone clips get the height they need
        const sameShape = keptZone && Math.abs(video.videoWidth / video.videoHeight / keptZone.ratio - 1) < 0.01;
        keepZoneLabel.classList.toggle('hidden', !(pendingClip && sameShape));
    });

    document.getElementById('trimSetupBtn').addEventListener('click', () => document.getElementById('setupCard').scrollIntoView({ block: 'center' }));
    document.getElementById('trimStartBtn').addEventListener('click', () => {
        if (!pendingClip) return;
        pendingClip.start = video.currentTime;
        document.getElementById('trimStartVal').textContent = `${video.currentTime.toFixed(2)}s`;
    });
    document.getElementById('trimEndBtn').addEventListener('click', () => {
        if (!pendingClip) return;
        pendingClip.end = video.currentTime;
        document.getElementById('trimEndVal').textContent = `${video.currentTime.toFixed(2)}s`;
    });
    document.getElementById('trimProcessBtn').addEventListener('click', () => processStaged(true));
    document.getElementById('trimWholeBtn').addEventListener('click', () => processStaged(false));

    videoUploadInput.addEventListener('change', (e) => {
        if (e.target.files && e.target.files[0]) {
            stageClip(e.target.files[0]);
            e.target.value = '';  // choosing the same file again still fires
        }
    });

    // 17. Drag & Drop on Viewport
    ['dragenter', 'dragover'].forEach(name => {
        videoDropZone.addEventListener(name, (e) => {
            e.preventDefault();
            videoDropZone.classList.add('is-over');
        });
    });

    ['dragleave', 'drop'].forEach(name => {
        videoDropZone.addEventListener(name, (e) => {
            e.preventDefault();
            videoDropZone.classList.remove('is-over');
        });
    });

    videoDropZone.addEventListener('drop', (e) => {
        if (e.dataTransfer.files && e.dataTransfer.files[0]) {
            stageClip(e.dataTransfer.files[0]);
        }
    });

    // 18. Sample Pitch Demo
    samplePitchBtn.addEventListener('click', async () => {
        switchView('studio');
        loadingOverlay.classList.remove('hidden');
        loadingStatusText.textContent = 'Tracking the demo pitch';
        try {
            const response = await fetch('/api/sample');
            if (!response.ok) throw new Error('Failed to load sample pitch');
            const data = await response.json();
            calibrationTaps = null;  // taps belong to the previous clip's camera
            if (sourceUrl) URL.revokeObjectURL(sourceUrl);
            if (pendingClip) URL.revokeObjectURL(pendingClip.url);
            sourceUrl = pendingClip = null;
            trimDock.classList.add('hidden');
            updateTelemetry(data);
        } catch (err) {
            notify(`The demo pitch could not be loaded. ${err.message}`);
        } finally {
            loadingOverlay.classList.add('hidden');
        }
    });

    // 19. Keyboard Shortcuts
    window.addEventListener('keydown', (e) => {
        // Ignore if user is typing in an input
        if ((e.target.tagName === 'INPUT' && e.target.type !== 'range') || e.target.tagName === 'SELECT') return;
        if (e.ctrlKey || e.metaKey || e.altKey) return;  // Ctrl+Z, Ctrl+X, Alt+Left belong to the browser
        if (e.code !== 'Escape' && studioView.classList.contains('hidden')) return;

        const arrow = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.code];
        if (arrow && isZoneCalibrating && plateTaps === null) {
            e.preventDefault();
            const step = e.shiftKey ? 10 : 1;
            setZone({ ...strikeZone, cx: strikeZone.cx + arrow[0] * step, cy: strikeZone.cy + arrow[1] * step });
        } else if (e.code === 'Space' && e.target.matches('button:focus-visible, summary:focus-visible')) {
            return;  // reached with the keyboard: Space presses it
        } else if (e.code === 'Space') {
            e.preventDefault();
            playPauseBtn.click();
        } else if (e.code === 'ArrowLeft') {
            e.preventDefault();
            stepBackBtn.click();
        } else if (e.code === 'ArrowRight') {
            e.preventDefault();
            stepForwardBtn.click();
        } else if (e.key === 'z' || e.key === 'Z') {
            e.preventDefault();
            setCalibrationMode(!isZoneCalibrating);
        } else if (e.key === 'x' || e.key === 'X') {
            e.preventDefault();
            toggleZoneZoom();
        } else if (e.code === 'Escape') {
            if (currentZoom > 1.0) {
                applyZoom(1.0, true);
            }
            cancelCalibration();
            helpModal.classList.add('hidden');
        }
    });
    setTaps(null);
    setCall('none');
    setTrackingMode('baseball');
    settingsChanged();

    // 20. Help Modal
    helpModalBtn.addEventListener('click', () => helpModal.classList.remove('hidden'));
    closeHelpModalBtn.addEventListener('click', () => helpModal.classList.add('hidden'));
    helpModal.addEventListener('click', (e) => {
        if (e.target === helpModal) helpModal.classList.add('hidden');
    });

    // 21. Scorekeeping Controller (Phase B)
    let scoreCurrentGameId = null;
    let scoreCurrentState = null;

    // DOM Elements
    const scoreBoard = document.getElementById('scoreBoard');
    const scoreNewBtn = document.getElementById('scoreNewBtn');
    const scoreSetup = document.getElementById('scoreSetup');
    const scoreAway = document.getElementById('scoreAway');
    const scoreHome = document.getElementById('scoreHome');
    const scoreInnings = document.getElementById('scoreInnings');
    const scoreStartBtn = document.getElementById('scoreStartBtn');
    const scoreDisplay = document.getElementById('scoreDisplay');
    const scoreInningLabel = document.getElementById('scoreInningLabel');
    const scoreCount = document.getElementById('scoreCount');
    const scoreOuts = document.getElementById('scoreOuts');
    const scoreLine = document.getElementById('scoreLine');
    const scoreFinal = document.getElementById('scoreFinal');
    const scorePitchButtons = document.querySelectorAll('[data-pitch]');
    const scorePlayPicker = document.getElementById('scorePlayPicker');
    const scorePlayButtons = document.querySelectorAll('[data-play]');
    const scoreAdjustBtn = document.getElementById('scoreAdjustBtn');
    const scoreUndoBtn = document.getElementById('scoreUndoBtn');
    const scoreAdjust = document.getElementById('scoreAdjust');
    const scoreBaseButtons = document.querySelectorAll('[data-base]');
    const scoreRunsPlus = document.getElementById('scoreRunsPlus');
    const scoreOutsPlus = document.getElementById('scoreOutsPlus');
    const scoreAdjustApply = document.getElementById('scoreAdjustApply');
    const scoreConfirm = document.getElementById('scoreConfirm');
    const scoreConfirmText = document.getElementById('scoreConfirmText');
    const scoreConfirmAdd = document.getElementById('scoreConfirmAdd');
    const scoreConfirmFoul = document.getElementById('scoreConfirmFoul');
    const scoreConfirmInPlay = document.getElementById('scoreConfirmInPlay');
    const scoreConfirmHbp = document.getElementById('scoreConfirmHbp');
    const scoreConfirmSkip = document.getElementById('scoreConfirmSkip');
    const scoreLogToggle = document.getElementById('scoreLogToggle');
    const scoreLog = document.getElementById('scoreLog');
    const scoreExport = document.getElementById('scoreExport');
    const scoreError = document.getElementById('scoreError');
    const scoreBallByBallFeed = document.getElementById('scoreBallByBallFeed');

    const pitcherNameInput = document.getElementById('pitcherNameInput');
    const pitcherPitchesVal = document.getElementById('pitcherPitchesVal');
    const pitcherStrikesVal = document.getElementById('pitcherStrikesVal');
    const pitcherStrikeRateVal = document.getElementById('pitcherStrikeRateVal');
    const pitcherKsVal = document.getElementById('pitcherKsVal');
    const pitcherBBsVal = document.getElementById('pitcherBBsVal');
    const pitcherRAsVal = document.getElementById('pitcherRAsVal');

    const batterNameInput = document.getElementById('batterNameInput');
    const batterABsVal = document.getElementById('batterABsVal');
    const batterHitsVal = document.getElementById('batterHitsVal');
    const batterAvgVal = document.getElementById('batterAvgVal');
    const batterHRsVal = document.getElementById('batterHRsVal');
    const batterKsVal = document.getElementById('batterKsVal');
    const batterBBsVal = document.getElementById('batterBBsVal');

    let scoreLastAddedVideoId = null;
    let scorePendingPitch = null;

    // Storage helpers
    function scoreGetStoredId() {
        try {
            return localStorage.getItem('velopath.gameId');
        } catch (e) {
            return null;
        }
    }

    function scoreSetStoredId(id) {
        try {
            if (id) {
                localStorage.setItem('velopath.gameId', id);
            } else {
                localStorage.removeItem('velopath.gameId');
            }
        } catch (e) {}
    }

    // Error display helpers
    function scoreShowError(msg) {
        if (!scoreError) return;
        scoreError.textContent = msg;
        scoreError.classList.remove('hidden');
    }

    function scoreHideError() {
        if (!scoreError) return;
        scoreError.textContent = '';
        scoreError.classList.add('hidden');
    }

    // scoreCall helper
    async function scoreCall(path, body) {
        try {
            const opts = {
                method: body !== undefined ? 'POST' : 'GET',
                headers: {}
            };
            if (body !== undefined) {
                opts.headers['Content-Type'] = 'application/json';
                opts.body = JSON.stringify(body);
            }
            const res = await fetch(path, opts);
            if (!res.ok) {
                let detail = res.statusText || 'Request failed';
                try {
                    const errData = await res.json();
                    if (errData && errData.detail) detail = errData.detail;
                } catch (e) {}
                scoreShowError(detail);
                if (res.status === 404 && path.startsWith('/api/games/')) {
                    scoreSetStoredId(null);
                    scoreCurrentGameId = null;
                    scoreRender(null);
                }
                throw new Error(detail);
            }
            scoreHideError();
            const data = await res.json();
            if (data && data.id) {
                scoreCurrentGameId = data.id;
                scoreSetStoredId(data.id);
            }
            const st = data && data.state ? data.state : data;
            scoreRender(st);
            return st;
        } catch (err) {
            throw err;
        }
    }

    // scoreRender(state)
    function scoreRender(state) {
        scoreCurrentState = state;
        if (!state) {
            if (scoreSetup) scoreSetup.classList.remove('hidden');
            if (scoreDisplay) scoreDisplay.classList.add('hidden');
            if (scoreConfirm) scoreConfirm.classList.add('hidden');
            [scoreBoard, scoreExport, scoreNewBtn].forEach(el => el.classList.add('hidden'));
            scoreLog.replaceChildren();
            scoreComputePlayerStats(null);
            scoreRenderBallByBall(null);
            studioMatchTitle.textContent = 'Scorebook';
            studioMatchScore.textContent = '';
            studioMatchState.textContent = 'No game running. Start one to keep score with your pitches.';
            return;
        }

        if (scoreSetup) scoreSetup.classList.add('hidden');
        if (scoreDisplay) scoreDisplay.classList.remove('hidden');
        [scoreBoard, scoreExport, scoreNewBtn].forEach(el => el.classList.remove('hidden'));
        scoreSwapPlayers(state.top);

        // 1. Inning label
        if (scoreInningLabel) {
            scoreInningLabel.textContent = (state.top ? '▲ ' : '▼ ') + state.inning;
        }

        // 2. Count
        if (scoreCount) {
            scoreCount.textContent = `${state.balls}-${state.strikes}`;
        }

        // 3. Outs (3 dots)
        if (scoreOuts) {
            while (scoreOuts.firstChild) {
                scoreOuts.removeChild(scoreOuts.firstChild);
            }
            for (let i = 0; i < 3; i++) {
                const dot = document.createElement('span');
                const isOut = i < state.outs;
                if (isOut) dot.className = 'is-out';
                scoreOuts.appendChild(dot);
            }
        }

        // 4. Diamond SVG bases
        [0, 1, 2].forEach(i => document.getElementById(`scoreBase${i}`).classList.toggle('base-occupied', Boolean(state.bases && state.bases[i])));

        // 5. Final game banner
        if (scoreFinal) {
            if (state.over) {
                const winnerName = state.winner === 'away' ? state.away : (state.winner === 'home' ? state.home : 'Tied');
                scoreFinal.textContent = `Final score ${state.runs[0]}-${state.runs[1]}, ${state.winner === 'away' || state.winner === 'home' ? `${winnerName} win` : 'tied'}`;
                scoreFinal.classList.remove('hidden');
            } else {
                scoreFinal.textContent = '';
                scoreFinal.classList.add('hidden');
            }
        }

        // 6. Line Score table
        if (scoreLine) {
            while (scoreLine.firstChild) {
                scoreLine.removeChild(scoreLine.firstChild);
            }
            const totalCols = Math.max(state.innings || 9, state.inning || 1);

            // thead
            const thead = document.createElement('thead');
            const headRow = document.createElement('tr');

            const thTeam = document.createElement('th');
            thTeam.textContent = 'Team';
            headRow.appendChild(thTeam);

            for (let c = 1; c <= totalCols; c++) {
                const th = document.createElement('th');
                th.textContent = String(c);
                headRow.appendChild(th);
            }
            const thR = document.createElement('th');
            thR.textContent = 'R';
            headRow.appendChild(thR);
            thead.appendChild(headRow);
            scoreLine.appendChild(thead);

            // tbody
            const tbody = document.createElement('tbody');
            const awayLine = (state.line && state.line.away) || [];
            const homeLine = (state.line && state.line.home) || [];

            // Away row
            const trAway = document.createElement('tr');
            const tdAwayName = document.createElement('td');
            tdAwayName.textContent = state.away || 'Away';
            trAway.appendChild(tdAwayName);

            for (let c = 0; c < totalCols; c++) {
                const td = document.createElement('td');
                if (c < awayLine.length) {
                    td.textContent = String(awayLine[c]);
                } else if (state.over || state.inning > c + 1 || (state.inning === c + 1 && !state.top)) {
                    td.textContent = '0';
                } else {
                    td.textContent = '-';
                }
                trAway.appendChild(td);
            }
            const tdAwayR = document.createElement('td');
            tdAwayR.textContent = String(state.runs ? state.runs[0] : 0);
            trAway.appendChild(tdAwayR);
            tbody.appendChild(trAway);

            // Home row
            const trHome = document.createElement('tr');
            const tdHomeName = document.createElement('td');
            tdHomeName.textContent = state.home || 'Home';
            trHome.appendChild(tdHomeName);

            for (let c = 0; c < totalCols; c++) {
                const td = document.createElement('td');
                if (c < homeLine.length) {
                    td.textContent = String(homeLine[c]);
                } else if (state.over && c >= (state.innings || 9) - 1 && homeLine.length <= c && state.runs[1] > state.runs[0]) {
                    td.textContent = 'X';
                } else if (state.over || state.inning > c + 1) {
                    td.textContent = '0';
                } else {
                    td.textContent = '-';
                }
                trHome.appendChild(td);
            }
            const tdHomeR = document.createElement('td');
            tdHomeR.textContent = String(state.runs ? state.runs[1] : 0);
            trHome.appendChild(tdHomeR);
            tbody.appendChild(trHome);

            scoreLine.appendChild(tbody);
        }

        // 7. Buttons: awaiting_play & over conditions
        scorePitchButtons.forEach(btn => {
            btn.disabled = Boolean(state.awaiting_play || state.over);
        });

        if (scorePlayPicker) {
            if (state.awaiting_play && !state.over) {
                scorePlayPicker.classList.remove('hidden');
            } else {
                scorePlayPicker.classList.add('hidden');
            }
        }

        if (scoreAdjustBtn) {
            scoreAdjustBtn.disabled = Boolean(state.over);
            if (state.over && scoreAdjust) {
                scoreAdjust.classList.add('hidden');
            }
        }

        scoreBaseButtons.forEach((btn, idx) => {
            const isOcc = Boolean(state.bases && state.bases[idx]);
            btn.setAttribute('aria-pressed', String(isOcc));
        });

        // 8. Confirm bar state sync if open
        const confirmButtons = [scoreConfirmAdd, scoreConfirmFoul, scoreConfirmInPlay, scoreConfirmHbp, scoreConfirmSkip];
        if (state.over) {
            if (scoreConfirmText && scoreConfirm && !scoreConfirm.classList.contains('hidden')) {
                scoreConfirmText.textContent = "The game is over, so this pitch was not added";
            }
            confirmButtons.forEach(btn => { if (btn) btn.disabled = true; });
        } else if (state.awaiting_play) {
            if (scoreConfirmText && scoreConfirm && !scoreConfirm.classList.contains('hidden')) {
                scoreConfirmText.textContent = "Say what happened to the ball in play first, in the scorebook";
            }
            confirmButtons.forEach(btn => { if (btn) btn.disabled = true; });
        } else {
            confirmButtons.forEach(btn => { if (btn) btn.disabled = false; });
        }

        // 9. Game Log & CSV Export (Phase D)
        if (scoreExport) {
            scoreExport.href = scoreCurrentGameId ? `/api/games/${scoreCurrentGameId}/export.csv` : '#';
        }

        if (scoreLog) {
            while (scoreLog.firstChild) {
                scoreLog.removeChild(scoreLog.firstChild);
            }
            const events = (state.log || []).slice(-30).reverse();
            events.forEach(entry => {
                const half = entry.top ? 'Top' : 'Bottom';
                const count = `${entry.balls}-${entry.strikes}`;
                const mphStr = entry.mph != null ? `, ${entry.mph} mph` : '';
                const item = document.createElement('div');
                item.textContent = `${half} ${entry.inning}, ${scoreKind(entry).toLowerCase()}, ${count}${mphStr}`;
                scoreLog.appendChild(item);
            });
        }

        // 10. Live Player Stats & Ball-by-Ball Feed
        scoreComputePlayerStats(state);
        scoreRenderBallByBall(state);

        // 11. Short version on the pitch page
        const runs = state.runs || [0, 0];
        studioMatchTitle.textContent = `${state.away} at ${state.home}`;
        studioMatchScore.textContent = `${runs[0]}-${runs[1]}`;
        studioMatchState.textContent = state.over ? 'Final' : `${state.top ? 'Top' : 'Bottom'} ${state.inning}, count ${state.balls}-${state.strikes}, ${state.outs} out`;
    }

    // The two teams have their own pitcher and batter, so the names change with the half inning
    const scorePlayers = {};
    let scorePlayersTop = null;
    function scoreSwapPlayers(top) {
        if (top === scorePlayersTop) return;
        if (scorePlayersTop !== null) scorePlayers[scorePlayersTop] = [pitcherNameInput.value, batterNameInput.value];
        [pitcherNameInput.value, batterNameInput.value] = scorePlayers[top] || ['', ''];
        scorePlayersTop = top;
    }

    const SCORE_KINDS = {
        ball: 'Ball', strike: 'Strike', foul: 'Foul', hbp: 'Hit by pitch', in_play: 'In play', out: 'Out', single: 'Single', double: 'Double',
        triple: 'Triple', home_run: 'Home run', error: 'Error', sac_fly: 'Sacrifice fly', double_play: 'Double play', adjust: 'Correction',
    };
    function scoreKind(ev) {
        return ev.kind === 'strike' && ev.strikes === 3 ? 'Strikeout' : ev.kind === 'ball' && ev.balls === 4 ? 'Walk' : SCORE_KINDS[ev.kind] || ev.kind;
    }

    // Stats of the named player, or of the whole side while no name is entered
    function scoreComputePlayerStats(state) {
        const all = (state && state.log) || [];
        const scored = all.map((ev, i) => {  // runs that came in on this event
            const side = ev.top ? 0 : 1;
            return (ev.runs?.[side] || 0) - (all[i - 1]?.runs?.[side] || 0);
        });
        const pick = (role, name) => all.map((ev, i) => ({ ...ev, scored: scored[i], label: scoreKind(ev) }))
            .filter(ev => ev.top === state.top && (!name || ev[role] === name));
        const count = (events, ...labels) => events.filter(ev => labels.includes(ev.label)).length;
        const HITS = ['Single', 'Double', 'Triple', 'Home run'];

        const p = pick('pitcher', pitcherNameInput.value.trim());
        const balls = count(p, 'Ball', 'Walk'), strikes = count(p, 'Strike', 'Strikeout', 'Foul', 'In play');
        const pitches = balls + strikes + count(p, 'Hit by pitch');
        pitcherPitchesVal.textContent = pitches;
        pitcherStrikesVal.textContent = `${strikes} / ${balls}`;
        pitcherStrikeRateVal.textContent = `${pitches ? Math.round(strikes / pitches * 100) : 0}%`;
        pitcherKsVal.textContent = count(p, 'Strikeout');
        pitcherBBsVal.textContent = count(p, 'Walk');
        pitcherRAsVal.textContent = p.reduce((sum, ev) => sum + ev.scored, 0);

        const b = pick('batter', batterNameInput.value.trim());
        const hits = count(b, ...HITS), atBats = hits + count(b, 'Strikeout', 'Out', 'Double play', 'Error');
        batterABsVal.textContent = atBats;
        batterHitsVal.textContent = hits;
        batterAvgVal.textContent = atBats ? (hits / atBats).toFixed(3).replace(/^0/, '') : '.000';
        batterHRsVal.textContent = count(b, 'Home run');
        batterKsVal.textContent = count(b, 'Strikeout');
        batterBBsVal.textContent = count(b, 'Walk');

        [['pitcher', 'pitcherNames'], ['batter', 'batterNames']].forEach(([role, id]) => {
            const names = [...new Set(all.filter(ev => ev.top === state.top && ev[role]).map(ev => ev[role]))];
            document.getElementById(id).replaceChildren(...names.map(n => { const o = document.createElement('option'); o.value = n; return o; }));
        });
    }

    function scoreRenderBallByBall(state) {
        const log = (state && state.log) || [];
        const el = (tag, cls, text) => { const e = document.createElement(tag); e.className = cls; e.textContent = text; return e; };
        if (!log.length) {
            scoreBallByBallFeed.replaceChildren(el('p', 'muted', state ? 'The first pitch will show here.' : 'Pitches show here once a game is running.'));
            return;
        }
        scoreBallByBallFeed.replaceChildren(...log.slice().reverse().map(ev => {
            const row = el('div', 'play', '');
            const kind = el('span', '', scoreKind(ev));
            if (ev.kind === 'strike' || ev.kind === 'ball') kind.dataset.call = ev.kind;
            row.append(el('span', 'num', `${ev.top ? '▲' : '▼'}${ev.inning}`), kind, el('span', 'num', ev.kind in { ball: 1, strike: 1, foul: 1 } ? `${ev.balls}-${ev.strikes}` : ''));
            const who = ev.pitcher && ev.batter ? `${ev.pitcher} to ${ev.batter}` : ev.batter || ev.pitcher;
            const more = [who, ev.mph != null && `${ev.mph} mph`].filter(Boolean).join(', ');
            if (more) row.append(el('small', '', more));
            return row;
        }));
    }

    [pitcherNameInput, batterNameInput].forEach(input => input.addEventListener('input', () => {
        if (scoreCurrentState) scoreComputePlayerStats(scoreCurrentState);
    }));

    // Every pitch is saved with who threw it and who was batting; the next batter starts with an empty name
    async function scorePitch(body) {
        const names = { pitcher: pitcherNameInput.value.trim(), batter: batterNameInput.value.trim() };
        scoreAfterPlay(await scoreCall(`/api/games/${scoreCurrentGameId}/pitch`, { ...body, ...names }));
    }

    function scoreAfterPlay(state) {
        const last = state.log[state.log.length - 1];
        if (!last || ['Ball', 'Strike', 'Foul', 'In play', 'Correction'].includes(scoreKind(last))) return;
        if (scorePlayers[last.top]) scorePlayers[last.top][1] = '';
        if (state.top === last.top) batterNameInput.value = '';
        scoreComputePlayerStats(state);
    }

    // Phase C: Offer pitch result in #scoreConfirm
    function scoreOfferConfirm(data) {
        if (!data || !scoreCurrentGameId || !scoreCurrentState) {
            if (scoreConfirm) scoreConfirm.classList.add('hidden');
            return;
        }

        // Rule 1: Offer only when pitch_detected === true, zone_calibrated === true and call is STRIKE or BALL.
        // For SET ZONE, NO PITCH DETECTED or normal mode: do not auto-suggest.
        if (activeTrackingMode === 'normal' || (data.mode && data.mode === 'normal')) {
            if (scoreConfirm) scoreConfirm.classList.add('hidden');
            return;
        }
        if (data.pitch_detected !== true || data.zone_calibrated !== true) {
            if (scoreConfirm) scoreConfirm.classList.add('hidden');
            return;
        }
        if (data.call !== 'STRIKE' && data.call !== 'BALL') {
            if (scoreConfirm) scoreConfirm.classList.add('hidden');
            return;
        }

        // Rule 3: No double counting - remember last data.video_id added
        if (data.video_id && data.video_id === scoreLastAddedVideoId) {
            if (scoreConfirm) scoreConfirm.classList.add('hidden');
            return;
        }

        const mph = typeof data.velocity_mph === 'number' ? Math.round(data.velocity_mph * 10) / 10 : null;
        scorePendingPitch = {
            call: data.call,
            mph: mph,
            video_id: data.video_id || null
        };

        const confirmButtons = [scoreConfirmAdd, scoreConfirmFoul, scoreConfirmInPlay, scoreConfirmHbp, scoreConfirmSkip];

        // Rule 5: If the game is over or awaiting_play, show the bar disabled with the reason
        if (scoreCurrentState.over) {
            if (scoreConfirmText) scoreConfirmText.textContent = "The game is over, so this pitch was not added";
            confirmButtons.forEach(btn => { if (btn) btn.disabled = true; });
            if (scoreConfirm) scoreConfirm.classList.remove('hidden');
            return;
        }

        if (scoreCurrentState.awaiting_play) {
            if (scoreConfirmText) scoreConfirmText.textContent = "Say what happened to the ball in play first, in the scorebook";
            confirmButtons.forEach(btn => { if (btn) btn.disabled = true; });
            if (scoreConfirm) scoreConfirm.classList.remove('hidden');
            return;
        }

        confirmButtons.forEach(btn => { if (btn) btn.disabled = false; });
        const mphStr = mph !== null ? ` at ${mph.toFixed(1)} mph` : '';
        if (scoreConfirmText) scoreConfirmText.textContent = `Tracked: ${data.call.toLowerCase()}${mphStr}`;
        if (scoreConfirm) scoreConfirm.classList.remove('hidden');
    }
    window.scoreOfferConfirm = scoreOfferConfirm;

    // Event listeners
    if (scoreStartBtn) {
        scoreStartBtn.addEventListener('click', async () => {
            const away = (scoreAway && scoreAway.value.trim()) || 'Away';
            const home = (scoreHome && scoreHome.value.trim()) || 'Home';
            const innings = parseInt(scoreInnings && scoreInnings.value, 10) || 9;
            scoreLastAddedVideoId = null;
            scorePendingPitch = null;
            if (scoreConfirm) scoreConfirm.classList.add('hidden');
            try {
                await scoreCall('/api/games', { away, home, innings });
            } catch (e) {}
        });
    }

    if (scoreNewBtn) {
        scoreNewBtn.addEventListener('click', () => {
            if (!scoreCurrentState?.over && !confirm('Start a new game? The current game is not finished, and this page will no longer show it.')) return;
            Object.keys(scorePlayers).forEach(k => delete scorePlayers[k]);
            scorePlayersTop = null;
            pitcherNameInput.value = batterNameInput.value = '';
            scoreSetStoredId(null);
            scoreCurrentGameId = null;
            scoreLastAddedVideoId = null;
            scorePendingPitch = null;
            scoreHideError();
            if (scoreConfirm) scoreConfirm.classList.add('hidden');
            scoreRender(null);
        });
    }

    // Confirm bar actions: the pitch counts as added only once the server accepted it, so a failed call can be retried
    async function scoreAddPending(kind, source) {
        const pending = scorePendingPitch;
        if (!pending || !scoreCurrentGameId) return;
        const payload = { kind, source };
        if (pending.mph !== null) payload.mph = pending.mph;
        scorePendingPitch = null;  // a double click must not add it twice
        try {
            await scorePitch(payload);
            scoreLastAddedVideoId = pending.video_id;
            if (scoreConfirm) scoreConfirm.classList.add('hidden');
            if (kind === 'in_play') switchView('scorebook');  // that is where its outcome is chosen
        } catch (e) {
            scorePendingPitch = pending;
        }
    }

    if (scoreConfirmAdd) scoreConfirmAdd.addEventListener('click', () => scoreAddPending(scorePendingPitch?.call.toLowerCase(), 'abs'));
    if (scoreConfirmFoul) scoreConfirmFoul.addEventListener('click', () => scoreAddPending('foul', 'manual'));
    if (scoreConfirmInPlay) scoreConfirmInPlay.addEventListener('click', () => scoreAddPending('in_play', 'manual'));
    if (scoreConfirmHbp) scoreConfirmHbp.addEventListener('click', () => scoreAddPending('hbp', 'manual'));

    if (scoreConfirmSkip) {
        scoreConfirmSkip.addEventListener('click', () => {
            if (scorePendingPitch) {
                scoreLastAddedVideoId = scorePendingPitch.video_id;
            }
            if (scoreConfirm) scoreConfirm.classList.add('hidden');
        });
    }

    scorePitchButtons.forEach(btn => {
        btn.addEventListener('click', async () => {
            if (!scoreCurrentGameId) return;
            const kind = btn.getAttribute('data-pitch');
            try {
                await scorePitch({ kind, source: 'manual' });
            } catch (e) {}
        });
    });

    scorePlayButtons.forEach(btn => {
        btn.addEventListener('click', async () => {
            if (!scoreCurrentGameId) return;
            const outcome = btn.getAttribute('data-play');
            try {
                scoreAfterPlay(await scoreCall(`/api/games/${scoreCurrentGameId}/play`, { outcome }));
            } catch (e) {}
        });
    });

    if (scoreAdjustBtn) {
        scoreAdjustBtn.addEventListener('click', () => {
            if (!scoreAdjust) return;
            scoreAdjust.classList.toggle('hidden');
            if (scoreRunsPlus) scoreRunsPlus.value = '0';
            if (scoreOutsPlus) scoreOutsPlus.value = '0';
        });
    }

    scoreBaseButtons.forEach((btn) => {
        btn.addEventListener('click', () => {
            btn.setAttribute('aria-pressed', String(btn.getAttribute('aria-pressed') !== 'true'));
        });
    });

    if (scoreAdjustApply) {
        scoreAdjustApply.addEventListener('click', async () => {
            if (!scoreCurrentGameId) return;
            const b = [false, false, false];
            scoreBaseButtons.forEach((btn, idx) => {
                if (btn.getAttribute('aria-pressed') === 'true' && idx >= 0 && idx < 3) {
                    b[idx] = true;
                }
            });
            const runs = parseInt(scoreRunsPlus && scoreRunsPlus.value, 10) || 0;
            const outs = parseInt(scoreOutsPlus && scoreOutsPlus.value, 10) || 0;
            try {
                await scoreCall(`/api/games/${scoreCurrentGameId}/adjust`, { bases: b, runs, outs });
                if (scoreAdjust) scoreAdjust.classList.add('hidden');
                if (scoreRunsPlus) scoreRunsPlus.value = '0';
                if (scoreOutsPlus) scoreOutsPlus.value = '0';
            } catch (e) {}
        });
    }

    if (scoreUndoBtn) {
        scoreUndoBtn.addEventListener('click', async () => {
            if (!scoreCurrentGameId) return;
            try {
                await scoreCall(`/api/games/${scoreCurrentGameId}/undo`, {});
                scoreLastAddedVideoId = null;  // the undone pitch may be offered again
            } catch (e) {}
        });
    }

    if (scoreLogToggle) {
        scoreLogToggle.addEventListener('click', () => {
            if (scoreLog) scoreLog.classList.toggle('hidden');
        });
    }

    // On page load: check localStorage for saved game id
    function scoreInit() {
        const savedId = scoreGetStoredId();
        if (savedId) {
            scoreCurrentGameId = savedId;
            scoreCall(`/api/games/${savedId}`).catch(() => {
                if (!scoreGetStoredId()) return;  // 404: scoreCall already forgot the game
                scoreShowError('Could not load your saved game. Reload the page once the server is running.');
            });
        } else {
            scoreRender(null);
        }
    }
    scoreInit();
});

