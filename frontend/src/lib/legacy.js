// The tested page modules in static/ (explorer keys, explorer and checker
// messages, voice picking) load as classic scripts in index.html and publish
// themselves on window. These getters read them lazily, after they load.
// tests/js/ keeps testing the same files.
export const ExplorerKeys = () => window.ExplorerKeys;
export const ExplorerPage = () => window.ExplorerPage;
export const ExplorerLanguage = () => window.ExplorerLanguage;
export const CheckerLanguage = () => window.CheckerLanguage;
