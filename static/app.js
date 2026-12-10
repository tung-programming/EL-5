document.addEventListener("DOMContentLoaded", () => {
	const checkStepForm = document.getElementById("check-step-form");
	const explorerForm = document.getElementById("explorer-form");
	const previousInput = document.getElementById("previous-equation");
	const currentInput = document.getElementById("current-equation");
	const expressionInput = document.getElementById("expression-input");
	const exploreButton = document.getElementById("explore-button");
	const resultStatus = document.getElementById("result-status");
	const resultAnnouncement = document.getElementById("result-announcement");
	const resultJson = document.getElementById("result-json");
	const repeatButton = document.getElementById("repeat-result");
	const detailButton = document.getElementById("more-detail");
	const stopButton = document.getElementById("stop-speech");
	const speechRate = document.getElementById("speech-rate");
	const speechRateValue = document.getElementById("speech-rate-value");
	const explorerContainer = document.getElementById("explorer");
	const explorerStatus = document.getElementById("explorer-status");
	const explorerLive = document.getElementById("explorer-live");
	const helpPanel = document.getElementById("explorer-help");
	const newProblemButton = document.getElementById("new-problem");
	const historyList = document.getElementById("step-history-list");
	const historyEmpty = document.getElementById("history-empty");

	// The step checker's own language (Hindi and Kannada are drafts). It is
	// separate from the explorer's menu; the server answers in it when every
	// sentence has a translation, and explanation.lang says which it used.
	const checkerLanguage = document.getElementById("checker-language");
	const checkerDraft = document.getElementById("checker-draft");
	try {
		const saved = localStorage.getItem("checker-language");
		if (CheckerLanguage.LANGUAGES.includes(saved)) checkerLanguage.value = saved;
	} catch {}
	const say = (lang, id, values) => CheckerLanguage.message(lang, id, values);

	function showCheckerDraft() {
		const lang = checkerLanguage.value;
		const note = say(lang, "DRAFT");
		checkerDraft.lang = lang;
		checkerDraft.textContent = note;
		checkerDraft.hidden = !note;
	}
	showCheckerDraft();

	const language = document.getElementById("explorer-language");
	const shortcutToggle = document.getElementById("explore-shortcut");
	try {
		const saved = localStorage.getItem("explorer-language");
		if (ExplorerLanguage.LANGUAGES.includes(saved)) language.value = saved;
		if (localStorage.getItem("explore-shortcut") === "off") shortcutToggle.checked = false;
	} catch {}
	// The language of the tree on screen. The menu can differ from it while a
	// switch is still loading.
	let explorerLang = language.value;
	let explorerView = null;
	let explorerTree = null;
	let explorerNodes = new Map();
	let latestAnnouncement = "";
	let latestDetail = "";
	// What Read aloud says for a checker result: the same text with its maths in
	// words (explanation.spoken from the server). Screen readers get the text.
	let latestSpoken = "";
	let latestDetailSpoken = "";
	// The language of the latest result text and its detail (explanation.lang).
	let latestLang = "en-IN";
	let latestDetailLang = "en-IN";
	// Where latestDetail came from: "explorer" text is in the explorer language
	// and must be spoken in it, even after the explorer is closed (audit H3).
	let latestDetailTarget = "result";
	let latestAnnouncementTarget = "result";
	let explorerRequest = 0;
	// The expression on screen in the explorer, and its text in each language
	// loaded so far (lang -> Map of node id -> spoken text).
	let explorerExpression = "";
	let explorerTexts = new Map();
	let languageSwitchRequest = 0;
	// The correct steps of the current problem, oldest first: {equation, note}.
	let stepHistory = [];

	function rememberAnnouncement(text, target, spoken = text, lang = "en-IN") {
		if (!text) return;
		latestAnnouncement = text;
		latestSpoken = spoken || text;
		latestLang = lang;
		latestAnnouncementTarget = target;
		repeatButton.disabled = false;
	}

	function indexExplorerNodes(root) {
		const nodes = new Map();
		if (!root) return nodes;
		const pending = [root];
		while (pending.length) {
			const node = pending.pop();
			nodes.set(node.id, node);
			(node.children || []).forEach((child) => pending.push(child));
		}
		return nodes;
	}

	function announcementMode() {
		return document.querySelector('input[name="announcement-mode"]:checked').value;
	}

	function speechAvailable() {
		return "speechSynthesis" in window && typeof window.SpeechSynthesisUtterance === "function";
	}

	// ---- Speech ---------------------------------------------------------------
	// Explorer: a voice on this computer is used first, in every language. The
	// server's Sarvam voice is only for Hindi or Kannada when the computer has no
	// such voice (docs/explorer_audit.md A1, A2). Checker results are read by the
	// Sarvam voice first (speakResult, below).
	const SERVER_VOICE_DELAY = 250; // ms; rapid arrow presses fetch only where the student stops
	const AUDIO_CACHE_SIZE = 64;
	let speechToken = 0; // bumped by every cancel and every new announcement
	let voicesPromise = null;
	let serverVoiceUnavailable = false; // set after a 404 or 503, for this visit
	let serverTimer = 0;
	let pendingAudio = null;
	let serverAudio = null;
	let audioUrl = "";
	const audioCache = new Map(); // "lang|text" -> Blob, oldest first

	function cancelSpeech() {
		speechToken++;
		window.clearTimeout(serverTimer);
		if (pendingAudio) pendingAudio.abort();
		if (serverAudio) serverAudio.pause();
		if (audioUrl) URL.revokeObjectURL(audioUrl);
		pendingAudio = serverAudio = null;
		audioUrl = "";
		if (speechAvailable()) window.speechSynthesis.cancel();
	}

	// Chrome lists no voices until it has loaded them (A1): wait for them once.
	function voicesReady() {
		if (!speechAvailable()) return Promise.resolve([]);
		const now = window.speechSynthesis.getVoices();
		if (now.length) return Promise.resolve(now);
		if (!voicesPromise) voicesPromise = ExplorerPage.waitForVoices(window.speechSynthesis, 1500);
		return voicesPromise;
	}

	function speak(text, lang = "en-IN") {
		if (!text) return;
		rememberAnnouncement(text, "explorer");
		// Safety net: Hindi or Kannada script never goes to an English voice,
		// which would read only the digits and punctuation (audit H3).
		lang = ExplorerPage.speechLanguage(text, lang);
		const token = ++speechToken;
		voicesReady().then((voices) => {
			if (token !== speechToken) return; // cancelled, or a newer announcement started
			const voice = ExplorerPage.pickVoice(voices, lang);
			if (voice || (lang === "en-IN" && speechAvailable())) {
				speakInBrowser(text, lang, voice);
			} else if (lang !== "en-IN" && !serverVoiceUnavailable) {
				scheduleServerVoice(text, lang, token);
			} else {
				voiceUnavailable(lang, lang === "en-IN" ? "" : "The server voice is not available either.");
			}
		});
	}

	// Shows which voice is reading, so a wrong voice is easy to spot.
	const voiceNote = document.getElementById("explorer-voice");
	function showVoice(description) {
		voiceNote.textContent = "Reading aloud with " + description + ".";
		voiceNote.hidden = false;
	}

	function speakInBrowser(text, lang, voice, onSpeak = null) {
		if (onSpeak) onSpeak();
		else showVoice(voice ? `${voice.name} (${voice.lang}, ${voice.localService === false ? "online voice" : "on this computer"})` : "the browser's default voice");
		const utterance = new window.SpeechSynthesisUtterance(text);
		utterance.lang = lang;
		if (voice) utterance.voice = voice;
		utterance.rate = Number(speechRate.value);
		window.speechSynthesis.speak(utterance);
	}

	function voiceUnavailable(lang, detail = "") {
		const name = lang === "en-IN" ? "English" : lang === "hi-IN" ? "Hindi" : "Kannada";
		setExplorerStatus("error",
			`No ${name} voice is available. ${detail ? detail + " " : ""}` +
			`Install a ${name} voice on this computer, or choose Screen reader under Announcements.`);
	}

	function scheduleServerVoice(text, lang, token) {
		const key = lang + "|" + text;
		if (audioCache.has(key)) {
			playServerAudio(audioCache.get(key), lang, token);
			return;
		}
		window.clearTimeout(serverTimer);
		serverTimer = window.setTimeout(() => fetchServerVoice(text, lang, token, key), SERVER_VOICE_DELAY);
	}

	async function fetchServerVoice(text, lang, token, key) {
		if (token !== speechToken) return;
		const request = new AbortController();
		pendingAudio = request;
		try {
			const response = await fetch("/api/explorer-speech", {
				method: "POST",
				signal: request.signal,
				headers: { "Content-Type": "application/json" },
				body: JSON.stringify({ text, lang }),
			});
			if (!response.ok) {
				if (response.status === 404 || response.status === 503) serverVoiceUnavailable = true;
				const messages = {
					404: "The server has no speech endpoint; restart the app.",
					429: "The server voice limit was reached; wait a minute.",
					503: "The server voice is not set up (it needs SARVAM_API_KEY).",
				};
				throw new Error(messages[response.status] || "The server voice request failed.");
			}
			const blob = await response.blob();
			audioCache.set(key, blob);
			while (audioCache.size > AUDIO_CACHE_SIZE) audioCache.delete(audioCache.keys().next().value);
			if (token === speechToken) playServerAudio(blob, lang, token);
		} catch (error) {
			if (!request.signal.aborted && token === speechToken) voiceUnavailable(lang, error.message);
		} finally {
			if (pendingAudio === request) pendingAudio = null;
		}
	}

	function playServerAudio(blob, lang, token,
		onPlay = () => showVoice(`the server's Sarvam voice (${lang})`),
		onBlocked = () => voiceUnavailable(lang, "The browser blocked audio playback.")) {
		if (token !== speechToken) return;
		if (audioUrl) URL.revokeObjectURL(audioUrl);
		audioUrl = URL.createObjectURL(blob);
		serverAudio = new Audio(audioUrl);
		onPlay();
		serverAudio.playbackRate = Number(speechRate.value);
		serverAudio.play().catch(() => {
			if (token === speechToken) onBlocked();
		});
	}

	// ---- Checker results read aloud ---------------------------------------------
	// Results use the Sarvam voice (the explorer's voice, so the student hears one
	// voice everywhere). Without a key (503), at the limit (429), on a network
	// error or after RESULT_VOICE_TIMEOUT, the browser's voice reads instead.
	const RESULT_VOICE_TIMEOUT = 4000; // ms
	let resultVoiceUnavailable = false; // set after a 404 or 503, for this visit
	const resultVoiceNote = document.getElementById("result-voice");
	// Not showVoice: that note sits in the explorer panel.
	function showResultVoice(description) {
		resultVoiceNote.textContent = "Reading aloud with " + description + ".";
		resultVoiceNote.hidden = false;
	}

	function speakResult(text, lang = "en-IN") {
		if (!text) return;
		cancelSpeech();
		const token = speechToken;
		const key = lang + "|" + text;
		if (audioCache.has(key)) playResultAudio(audioCache.get(key), text, lang, token);
		else if (resultVoiceUnavailable) speakResultInBrowser(text, lang, token);
		else fetchResultVoice(text, lang, token, key);
	}

	async function fetchResultVoice(text, lang, token, key) {
		const request = new AbortController();
		pendingAudio = request;
		const timer = window.setTimeout(() => request.abort(), RESULT_VOICE_TIMEOUT);
		try {
			const response = await fetch("/api/check-speech", {
				method: "POST",
				signal: request.signal,
				headers: { "Content-Type": "application/json" },
				body: JSON.stringify({ text, lang }),
			});
			if (!response.ok) {
				if (response.status === 404 || response.status === 503) resultVoiceUnavailable = true;
				throw new Error(`Server voice: HTTP ${response.status}`);
			}
			const blob = await response.blob();
			audioCache.set(key, blob);
			while (audioCache.size > AUDIO_CACHE_SIZE) audioCache.delete(audioCache.keys().next().value);
			playResultAudio(blob, text, lang, token);
		} catch {
			// A cancel bumps speechToken (say nothing); a timeout does not (fall back).
			if (token === speechToken) speakResultInBrowser(text, lang, token);
		} finally {
			window.clearTimeout(timer);
			if (pendingAudio === request) pendingAudio = null;
		}
	}

	const LANGUAGE_NAMES = { "en-IN": "English", "hi-IN": "Hindi", "kn-IN": "Kannada" };
	// "the Sarvam voice" for English, "the Sarvam voice in Hindi (हिन्दी)" otherwise.
	function voiceName(voice, lang) {
		if (lang === "en-IN") return voice;
		return `${voice} in ${LANGUAGE_NAMES[lang]} (${CheckerLanguage.name(lang)})`;
	}

	function playResultAudio(blob, text, lang, token) {
		playServerAudio(blob, lang, token,
			() => showResultVoice(voiceName("the Sarvam voice", lang)),
			() => speakResultInBrowser(text, lang, token));
	}

	function speakResultInBrowser(text, lang, token) {
		const noVoice = (detail) => {
			resultVoiceNote.textContent = detail + " Choose Screen reader under Announcements.";
			resultVoiceNote.hidden = false;
		};
		if (!speechAvailable()) {
			noVoice("No voice can read aloud in this browser.");
			return;
		}
		voicesReady().then((voices) => {
			if (token !== speechToken) return;
			const voice = ExplorerPage.pickVoice(voices, lang);
			// English can use the default voice; Hindi or Kannada text must never
			// go to an English voice, which would read only its digits.
			if (!voice && lang !== "en-IN") {
				noVoice(`No ${LANGUAGE_NAMES[lang]} voice is on this computer, and the Sarvam voice is unavailable.`);
				return;
			}
			speakInBrowser(text, lang, voice, () => showResultVoice(voiceName("the browser voice", lang)));
		});
	}

	function writeLive(region, text) {
		if (!region || !text) return;
		region.textContent = "";
		const spokenLang = region.lang;
		window.setTimeout(() => {
			if (region.lang === spokenLang) region.textContent = text;
		}, 40);
	}

	// Read aloud says spokenText (maths in words); screen readers get displayText,
	// the same text as the status line.
	// `lang` is the language of both texts; screen readers switch voice from
	// the live region's lang attribute.
	function announceResult(displayText, spokenText = displayText, lang = "en-IN") {
		if (!displayText) return;
		rememberAnnouncement(displayText, "result", spokenText, lang);
		if (announcementMode() === "speech") {
			speakResult(spokenText || displayText, lang);
		} else {
			resultAnnouncement.lang = lang;
			writeLive(resultAnnouncement, displayText);
		}
	}

	function updateAnnouncementMode() {
		const screenReaderMode = announcementMode() === "screen-reader";
		resultAnnouncement.setAttribute("aria-live", screenReaderMode ? "polite" : "off");
		explorerLive.setAttribute("aria-live", screenReaderMode ? "polite" : "off");
		const speechControlsEnabled = !screenReaderMode;
		if (screenReaderMode) resultVoiceNote.hidden = true;
		speechRate.disabled = !speechControlsEnabled;
		stopButton.disabled = !speechControlsEnabled;
		cancelSpeech();
		if (explorerTree && !explorerContainer.hidden) renderExplorer(explorerTree, explorerLang);
	}

	function setStatus(status, message, lang = "en-IN") {
		resultStatus.dataset.status = status;
		resultStatus.lang = lang;
		resultStatus.textContent = message;
	}

	function setExplorerStatus(status, message) {
		explorerStatus.dataset.status = status;
		explorerStatus.textContent = message;
	}

	async function fetchJson(url, payload) {
		const response = await fetch(url, {
			method: "POST",
			headers: { "Content-Type": "application/json" },
			body: JSON.stringify(payload),
		});

		let data;
		try {
			data = await response.json();
		} catch {
			throw new Error("The server returned an unreadable response.");
		}
		if (!response.ok) {
			throw new Error(data.detail || "Request failed.");
		}
		return data;
	}

	// An explorer tree in `lang`. A server started before Hindi and Kannada were
	// added ignores "lang" and answers in English: say so instead of reading
	// English text with a Hindi or Kannada voice.
	const SCRIPTS = { "hi-IN": /[\u0900-\u097f]/, "kn-IN": /[\u0c80-\u0cff]/ };
	async function fetchExplorerTree(expression, lang) {
		const tree = await fetchJson("/api/parse-expression", { expression, lang });
		if (SCRIPTS[lang] && !SCRIPTS[lang].test(tree.spoken_quick || "")) {
			throw new Error(
				"The server answered in English, so it is running old code. " +
				"Stop it, start it again with: uvicorn app:app --reload, then refresh this page.");
		}
		return tree;
	}

	// The spoken text of every node of a tree, by node id.
	function explorerTextsOf(tree) {
		const texts = new Map();
		indexExplorerNodes(tree).forEach((node, id) => {
			texts.set(id, {
				spoken_quick: node.spoken_quick,
				spoken_detailed: node.spoken_detailed,
				spoken_context: node.spoken_context,
			});
		});
		return texts;
	}

	function renderExplorer(tree, lang) {
		if (explorerView) explorerView.destroy();
		explorerLang = lang;
		explorerContainer.lang = explorerLive.lang = lang;
		explorerNodes = indexExplorerNodes(tree);
		explorerContainer.hidden = false;
		explorerView = window.ExplorerKeys.createView(explorerContainer, tree, {
			onExit: () => {
				explorerContainer.hidden = true;
				exploreButton.focus();
			},
			document: window.document,
			liveRegion: explorerLive,
			helpPanel,
			mode: announcementMode() === "speech" ? "speech" : "screen-reader",
			speak: (text) => speak(text, explorerLang),
			localizeAnnouncement: (text, key) => ExplorerLanguage.announce(explorerLang, text, key),
			openingText: () => ExplorerLanguage.opening(tree, lang),
			extraHelpItems: ExplorerLanguage.EXTRA_HELP,
			cancelSpeech,
			schedule: (fn) => window.setTimeout(fn, 25),
		});
		decorateExplorer();
		const opened = explorerView.open();
		if (!opened.focused) {
			throw new Error("The browser could not move focus into the explorer.");
		}
	}

	function clearExplorer() {
		cancelSpeech();
		if (explorerView) explorerView.destroy();
		explorerView = null;
		explorerTree = null;
		explorerNodes.clear();
		explorerContainer.replaceChildren();
		explorerContainer.hidden = true;
		helpPanel.hidden = true;
		if (latestAnnouncementTarget === "explorer") {
			latestAnnouncement = "";
			repeatButton.disabled = true;
			latestDetail = "";
			detailButton.disabled = true;
		}
	}

	function announceExplorerMessage(text) {
		rememberAnnouncement(text, "explorer");
		if (announcementMode() === "speech") {
			cancelSpeech();
			speak(text, explorerLive.lang || "en-IN");
		} else {
			writeLive(explorerLive, text);
		}
	}

	function sameEquation(a, b) {
		return a.replace(/\s+/g, "").toLowerCase() === b.replace(/\s+/g, "").toLowerCase();
	}

	// "x = 3", "x = -2.5", "x = 8/3" or the same with the sides swapped.
	function isSolved(text) {
		const compact = text.replace(/\s+/g, "").toLowerCase();
		const value = "[+-]?\\d+(?:\\.\\d+)?(?:/\\d+)?";
		return new RegExp(`^x=${value}$`).test(compact) || new RegExp(`^${value}=x$`).test(compact);
	}

	function renderHistory() {
		historyList.replaceChildren();
		stepHistory.forEach((step, index) => {
			const item = document.createElement("li");
			const equation = document.createElement("span");
			equation.className = "step-equation";
			equation.textContent = step.equation;
			const note = document.createElement("span");
			note.className = "step-note";
			note.textContent = index === 0 ? "Starting equation" : step.note;
			item.append(equation, note);
			historyList.appendChild(item);
		});
		historyEmpty.hidden = stepHistory.length > 0;
	}

	function recordCorrectStep(previousText, currentText, note) {
		const last = stepHistory[stepHistory.length - 1];
		// A new or edited previous equation starts a new problem.
		if (!last || !sameEquation(last.equation, previousText)) {
			stepHistory = [{ equation: previousText, note: "" }];
		}
		stepHistory.push({ equation: currentText, note });
		renderHistory();
	}

	// The previous equation is typed once per problem. After the first check
	// it is locked (read-only, still focusable and read by screen readers);
	// only Start a new problem unlocks it. Until then it stays editable, so a
	// starting equation the server cannot read can be corrected.
	const previousLocked = document.getElementById("previous-locked");
	function lockPrevious(locked) {
		previousInput.readOnly = locked;
		previousLocked.hidden = !locked;
	}

	function startNewProblem() {
		cancelSpeech();
		stepHistory = [];
		renderHistory();
		lockPrevious(false);
		previousInput.value = "";
		currentInput.value = "";
		resultJson.textContent = "";
		latestDetail = "";
		detailButton.disabled = true;
		const lang = checkerLanguage.value;
		const message = say(lang, "NEW_PROBLEM");
		setStatus("idle", message, lang);
		previousInput.focus();
		announceResult(message, message, lang);
	}

	function focusAndSelect(input) {
		input.focus();
		input.select();
	}

	function showResult(data, previousText, currentText) {
		// The whole announcement is in the explanation's language, which is
		// English when the server had no complete translation.
		const lang = data.explanation?.lang || "en-IN";
		const concise = data.explanation?.concise || `The step is ${data.status}.`;
		const spokenConcise = data.explanation?.spoken?.concise || concise;
		const spokenStep = data.explanation?.spoken?.equation || currentText;
		// The page's sentence after the explanation, on screen and spoken.
		const both = (id) => [say(lang, id, { eq: currentText }), say(lang, id, { eq: spokenStep })];
		let after;

		// Move focus before announcing: focusing an input cancels page speech.
		if (data.status === "valid") {
			recordCorrectStep(previousText, currentText, concise);
			previousInput.value = currentText;
			currentInput.value = "";
			if (isSolved(currentText)) {
				after = both("SOLVED");
				newProblemButton.focus();
			} else {
				after = both("NOW_TYPE");
				currentInput.focus();
			}
		} else if (data.status === "invalid") {
			after = both("TRY_AGAIN");
			focusAndSelect(currentInput);
		} else {
			after = both("CHANGE_STEP");
			focusAndSelect(currentInput);
		}
		const message = `${concise} ${after[0]}`;
		const spoken = `${spokenConcise} ${after[1]}`;

		const word = say(lang, "STATUS_" + data.status) || data.status.toUpperCase();
		setStatus(data.status, `${word}: ${message}`, lang);
		resultJson.textContent = JSON.stringify(data, null, 2);
		latestDetail = data.explanation?.detailed || concise;
		latestDetailSpoken = data.explanation?.spoken?.detailed || latestDetail;
		latestDetailLang = lang;
		latestDetailTarget = "result";
		repeatButton.disabled = !latestAnnouncement && !concise;
		detailButton.disabled = !latestDetail;
		announceResult(message, spoken, lang);
	}

	// Visual-only maths for the explorer tree. Screen readers keep using each
	// item's aria-label, so this is aria-hidden.
	function mathText(node) {
		if (!node) return "";
		const kids = node.children || [];
		const [a, b] = kids;
		switch (node.type) {
			case "Number":
				return String(node.value ?? "");
			case "Variable":
				return String(node.value || "x");
			case "Group":
				return `(${mathText(a)})`;
			case "Neg":
				return `\u2212${mathText(a)}`;
			case "Equation":
				return `${mathText(a)} = ${mathText(b)}`;
			case "Add":
				return `${mathText(a)} + ${mathText(b)}`;
			case "Sub":
				return `${mathText(a)} \u2212 ${mathText(b)}`;
			case "Div":
				return `${mathText(a)} / ${mathText(b)}`;
			case "Pow":
				return `${mathText(a)}^${mathText(b)}`;
			case "Mul": {
				const numberLike = a && (a.type === "Number" || (a.type === "Neg" && a.children?.[0]?.type === "Number"));
				const joins = b && ["Variable", "Group", "Pow"].includes(b.type);
				return numberLike && joins ? `${mathText(a)}${mathText(b)}` : `${mathText(a)} \u00d7 ${mathText(b)}`;
			}
			default:
				return node.value != null ? String(node.value) : "";
		}
	}

	function decorateExplorer() {
		explorerContainer.querySelectorAll('[role="treeitem"][data-node-id]').forEach((item) => {
			const node = explorerNodes.get(item.getAttribute("data-node-id"));
			const label = item.firstElementChild;
			if (!node || !label || label.tagName !== "SPAN") return;
			const row = document.createElement("span");
			row.className = "node-row";
			item.insertBefore(row, label);
			label.className = "node-name";
			row.appendChild(label);
			// Leaves like "Constant term 3" already show their value in the name.
			const symbols = mathText(node);
			if (symbols && ((node.children || []).length || !label.textContent.includes(symbols))) {
				const math = document.createElement("span");
				math.className = "node-math";
				math.setAttribute("aria-hidden", "true");
				math.textContent = symbols;
				row.appendChild(math);
			}
		});
	}

	function repeatLastAnnouncement() {
		if (!latestAnnouncement) return;
		if (announcementMode() === "speech") {
			if (latestAnnouncementTarget === "result") {
				speakResult(latestSpoken, latestLang);
				return;
			}
			cancelSpeech();
			const text = latestAnnouncement;
			const target = latestAnnouncementTarget;
			speak(text, target === "explorer" ? explorerLive.lang : "en-IN");
			rememberAnnouncement(text, target);
			return;
		}
		const region = latestAnnouncementTarget === "explorer" ? explorerLive : resultAnnouncement;
		if (region === resultAnnouncement) region.lang = latestLang;
		writeLive(region, latestAnnouncement);
	}

	function selectedNodeFocused(event) {
		const item = event.target && event.target.closest
			? event.target.closest('[role="treeitem"][data-node-id]')
			: null;
		if (!item) return;
		const node = explorerNodes.get(item.getAttribute("data-node-id"));
		if (!node) return;
		rememberAnnouncement(node.spoken_quick || node.role || "Equation part", "explorer");
		latestDetail = node.spoken_detailed || "";
		latestDetailTarget = "explorer";
		detailButton.disabled = !latestDetail;
	}

	checkStepForm.addEventListener("submit", async (event) => {
		event.preventDefault();

		const previousText = previousInput.value.trim();
		const currentText = currentInput.value.trim();
		const lang = checkerLanguage.value;
		if (!previousText || !currentText) {
			const missing = previousText ? currentInput : previousInput;
			const message = say(lang, previousText ? "TYPE_NEXT" : "TYPE_PREVIOUS");
			setStatus("error", message, lang);
			missing.focus();
			announceResult(message, message, lang);
			return;
		}
		const payload = {
			previous_equation: previousText,
			current_equation: currentText,
			lang,
		};
		const submitButton = checkStepForm.querySelector('button[type="submit"]');
		submitButton.disabled = true;

		try {
			cancelSpeech();
			setStatus("unknown", say(lang, "CHECKING"), lang);
			resultJson.textContent = "";
			const data = await fetchJson("/api/check-step", payload);
			lockPrevious(true);
			showResult(data, previousText, currentText);
		} catch (error) {
			// Parse errors come back in the chosen language; a network error or an
			// old server answers in English, and then the whole message is English.
			const errorLang = CheckerLanguage.languageOf(error.message, lang);
			setStatus("error", say(errorLang, "CHECK_FAILED_STATUS", { error: error.message }), errorLang);
			resultJson.textContent = JSON.stringify({ error: error.message }, null, 2);
			latestDetail = "";
			focusAndSelect(/previous|पिछला|ಹಿಂದಿನ/i.test(error.message) ? previousInput : currentInput);
			const message = say(errorLang, "CHECK_FAILED", { error: error.message });
			announceResult(message, message, errorLang);
		} finally {
			submitButton.disabled = false;
		}
	});

	explorerForm.addEventListener("submit", async (event) => {
		event.preventDefault();
		const requestId = ++explorerRequest;
		clearExplorer();
		setExplorerStatus("loading", "Parsing expression…");
		exploreButton.disabled = true;

		try {
			const lang = language.value;
			const expression = expressionInput.value;
			const tree = await fetchExplorerTree(expression, lang);
			if (requestId !== explorerRequest) return;
			explorerTree = tree;
			explorerExpression = expression;
			explorerTexts = new Map([[lang, explorerTextsOf(tree)]]);
			setExplorerStatus("success", "Expression parsed. Explorer is ready.");
			renderExplorer(tree, lang);
		} catch (error) {
			if (requestId !== explorerRequest) return;
			setExplorerStatus("error", `Could not explore this expression: ${error.message}`);
			explorerLive.lang = "en-IN";
			announceExplorerMessage(`Could not explore this expression. ${error.message}`);
		} finally {
			if (requestId === explorerRequest) exploreButton.disabled = false;
		}
	});

	document.querySelectorAll('input[name="announcement-mode"]').forEach((input) => {
		input.addEventListener("change", () => {
            try { localStorage.setItem("announcement-mode", announcementMode()); } catch {}
            updateAnnouncementMode();
        });
	});

	repeatButton.addEventListener("click", repeatLastAnnouncement);
	checkerLanguage.addEventListener("change", () => {
		try { localStorage.setItem("checker-language", checkerLanguage.value); } catch {}
		showCheckerDraft();
	});
	newProblemButton.addEventListener("click", startNewProblem);

	// Enter in the previous equation moves on to the step box while it is empty.
	previousInput.addEventListener("keydown", (event) => {
		if (event.key === "Enter" && !currentInput.value.trim()) {
			event.preventDefault();
			currentInput.focus();
		}
	});

	detailButton.addEventListener("click", () => {
		if (!latestDetail) return;
		if (latestDetailTarget === "explorer") announceExplorerMessage(latestDetail);
		else announceResult(latestDetail, latestDetailSpoken || latestDetail, latestDetailLang);
	});

	stopButton.addEventListener("click", cancelSpeech);

	speechRate.addEventListener("input", () => {
		speechRateValue.value = `${speechRate.value}x`;
		speechRateValue.textContent = `${speechRate.value}x`;
	});

	[previousInput, currentInput, expressionInput].forEach((input) => {
		input.addEventListener("focus", cancelSpeech);
	});

	async function loadExplorerTexts(lang) {
		if (!explorerTexts.has(lang)) {
			const tree = await fetchExplorerTree(explorerExpression, lang);
			explorerTexts.set(lang, explorerTextsOf(tree));
		}
		return explorerTexts.get(lang);
	}

	// Swap the text of every node in place. The keyboard module reads the text
	// from the same node objects, so focus and navigation are untouched.
	function applyExplorerTexts(texts) {
		texts.forEach((text, id) => {
			const node = explorerNodes.get(id);
			if (!node) return;
			Object.assign(node, text);
			const item = explorerContainer.querySelector(`[data-node-id="${CSS.escape(id)}"]`);
			if (!item) return;
			item.setAttribute("aria-label", node.spoken_quick);
			const label = item.querySelector(".node-name");
			if (label) label.textContent = node.spoken_quick;
		});
	}

	async function switchExplorerLanguage() {
		const lang = language.value;
		try { localStorage.setItem("explorer-language", lang); } catch {}
		if (!explorerView || explorerContainer.hidden || lang === explorerLang) return;
		const request = ++languageSwitchRequest;
		cancelSpeech();
		let texts;
		try {
			texts = await loadExplorerTexts(lang);
		} catch (error) {
			if (request !== languageSwitchRequest) return;
			language.value = explorerLang;
			setExplorerStatus("error", `Could not switch the explorer language: ${error.message}`);
			announceExplorerMessage(`Could not switch the explorer language. ${error.message}`);
			return;
		}
		if (request !== languageSwitchRequest || !explorerView || explorerContainer.hidden) return;
		applyExplorerTexts(texts);
		explorerLang = lang;
		explorerContainer.lang = explorerLive.lang = lang;
		const current = explorerNodes.get(explorerView.controller.getFocusId());
		latestDetail = current.spoken_detailed;
		latestDetailTarget = "explorer";
		detailButton.disabled = !latestDetail;
		announceExplorerMessage(ExplorerLanguage.name(lang) + ". " + current.spoken_quick);
	}
	language.addEventListener("change", switchExplorerLanguage);
	// E, H and K switch language while a part of the equation has focus.
	explorerContainer.addEventListener("keydown", (event) => {
		if (event.ctrlKey || event.metaKey || event.altKey || event.isComposing) return;
		const code = ExplorerLanguage.languageForKey(event.key);
		if (!code) return;
		event.preventDefault();
		if (!event.repeat && code !== language.value) {
			language.value = code;
			switchExplorerLanguage();
		}
	});
	explorerContainer.setAttribute("aria-keyshortcuts", "E H K");
    explorerContainer.addEventListener("focusin", selectedNodeFocused);
	new window.MutationObserver(() => {
		const text = explorerLive.textContent.trim();
		if (text) rememberAnnouncement(text, "explorer");
	}).observe(explorerLive, { childList: true, characterData: true, subtree: true });

	// X opens the explorer from outside a text box (docs/explorer_audit.md D1).
	// It is ignored inside the explorer, works on the language menu, and can be
	// turned off (WCAG 2.1.4).
	function updateShortcutHint() {
		const on = shortcutToggle.checked;
		exploreButton.textContent = on ? "Explore (X)" : "Explore";
		if (on) exploreButton.setAttribute("aria-keyshortcuts", "X");
		else exploreButton.removeAttribute("aria-keyshortcuts");
	}
	shortcutToggle.addEventListener("change", () => {
		try { localStorage.setItem("explore-shortcut", shortcutToggle.checked ? "on" : "off"); } catch {}
		updateShortcutHint();
	});
	updateShortcutHint();
	document.addEventListener("keydown", (event) => {
		const opens = ExplorerPage.isExploreShortcut(event, {
			enabled: shortcutToggle.checked,
			explorer: explorerContainer,
			allow: [language],
		});
		if (!opens) return;
		event.preventDefault();
		if (!exploreButton.disabled) explorerForm.requestSubmit(exploreButton);
	});
    try {
        const mode = localStorage.getItem("announcement-mode");
        if (mode === "speech" || mode === "screen-reader") document.querySelector('input[name="announcement-mode"][value="'+mode+'"]').checked = true;
    } catch {}
    updateAnnouncementMode();
});
document.addEventListener("DOMContentLoaded", () => {
    const language = document.getElementById("sample-language");
    const model = document.getElementById("sample-model");
    const player = document.getElementById("sample-player");
    const error = document.getElementById("sample-error");

    function selectRecording() {
        player.pause();
        error.hidden = true;
        player.src = "/static/voices/" + language.value + "-bulbul-" + model.value + ".mp3";
        player.setAttribute("aria-label", language.selectedOptions[0].textContent + " maths recording, " + model.selectedOptions[0].textContent);
        player.load();
    }
    language.addEventListener("change", selectRecording);
    model.addEventListener("change", selectRecording);
    player.addEventListener("error", () => { error.hidden = false; });
    player.addEventListener("play", () => { if (window.speechSynthesis) window.speechSynthesis.cancel(); });
    document.addEventListener("focusin", event => {
        if (event.target.matches("input[type=text], [role=treeitem]")) player.pause();
    });
    document.getElementById("stop-speech").addEventListener("click", () => player.pause());
});
