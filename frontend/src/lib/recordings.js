// Pre-recorded speech shipped with the page (assets/audio). Sarvam Bulbul v3,
// speaker "shubh", the app's own voice, recorded once, so playing them makes
// no server or Sarvam call. Scripts and how to re-record:
// docs/welcome_announcement.md.
import welcomeEn from "../assets/audio/welcome_en.mp3";
import welcomeHi from "../assets/audio/welcome_hi.mp3";
import welcomeKn from "../assets/audio/welcome_kn.mp3";
import helpEn from "../assets/audio/help_en.mp3";
import helpHi from "../assets/audio/help_hi.mp3";
import helpKn from "../assets/audio/help_kn.mp3";

/** The welcome (lib/welcome.js). */
export const WELCOME_AUDIO = { "en-IN": welcomeEn, "hi-IN": welcomeHi, "kn-IN": welcomeKn };

/** The ? key list: helpSpeech(lang) from lib/keyHelp.js, read aloud. */
export const HELP_AUDIO = { "en-IN": helpEn, "hi-IN": helpHi, "kn-IN": helpKn };
