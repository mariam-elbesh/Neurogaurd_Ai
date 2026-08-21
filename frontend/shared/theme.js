/* =====================================================
   NEUROGUARD — SHARED THEME / LANGUAGE PERSISTENCE
   Used by dashboard.html, clinical-dashboard.html and
   neuroguard.html so a preference set on one page is
   respected by the other two.

   Dark mode is expressed as `body.dark-mode`, which
   flips the token block in shared/theme.css.
===================================================== */
(function (global) {
    "use strict";

    var THEME_KEY = "ng_theme";
    var LANG_KEY = "ng_lang";

    function read(key, fallback) {
        try {
            return localStorage.getItem(key) || fallback;
        } catch (err) {
            return fallback;
        }
    }

    function write(key, value) {
        try {
            localStorage.setItem(key, value);
        } catch (err) {
            /* private mode / storage disabled — theme still applies for this page view */
        }
    }

    global.NeuroGuardTheme = {
        THEME_KEY: THEME_KEY,
        LANG_KEY: LANG_KEY,

        /* Stored theme, defaulting to light on first visit. */
        getTheme: function () {
            return read(THEME_KEY, "light") === "dark" ? "dark" : "light";
        },

        /* Apply + persist. Returns the theme actually applied. */
        applyTheme: function (theme) {
            var resolved = theme === "dark" ? "dark" : "light";
            document.body.classList.toggle("dark-mode", resolved === "dark");
            write(THEME_KEY, resolved);
            return resolved;
        },

        /* Stored language, defaulting to English. */
        getLang: function () {
            return read(LANG_KEY, "en") === "ar" ? "ar" : "en";
        },

        /* Persist language + set document direction. Text swapping stays page-local. */
        applyLangAttributes: function (lang) {
            var resolved = lang === "ar" ? "ar" : "en";
            document.documentElement.lang = resolved;
            document.documentElement.dir = resolved === "ar" ? "rtl" : "ltr";
            write(LANG_KEY, resolved);
            return resolved;
        }
    };
})(window);
