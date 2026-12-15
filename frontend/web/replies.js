// Replies by origin (notes/framework/interfaces.md, Section 8.3; ui_audit.md, decision 4). The gateway sends each page
// connection its number once, in a `page` message, as the connection opens, and tags every reply it stores in the state
// with the number of the connection whose request the reply answers: the state's `replies`, an object whose keys are
// the replies' paths and whose values are those numbers. A path names a field from the state's root by its keys joined
// by dots, an element of a list by its index from 0: "tone.message", "sources.2.message", "lockin.messages.demod",
// "request_message". A reply that `replies` tags is shown only on the page whose number it names, so that a page just
// opened, reloaded or opened in a second window shows none of the replies to requests made before; a reply it does not
// tag is the gateway's own (a source that ended, a filter that could not be loaded at a new rate) and is shown on every
// page that shows its panel, as is every reply of a state without `replies` (a gateway that does not tag, or a check's
// stand-in state). A reply to a request that came over an HTTP route is tagged with a number that names no page.
//
// Loaded before the page's own script. The page's script gives the `page` message of its connection to
// ScmReplies.hello and asks ScmReplies.mine(state, path) before it shows a reply. A panel with a connection of its own
// (the Record panel, record.js) takes a tracker of its own from ScmReplies.connection(), with the same three members.
// The shared header (header.js) keeps a connection of its own too, where a page registers none, and never calls the
// page's hello, so that the page's number stays the page's: its own connection's number goes to a tracker of its own
// (connection()), with which the Settings dialog (settings.js) reads the replies to its requests sent there.
"use strict";

(() => {
    function tracker() {
        let id = null;  // this connection's number, from its `page` message; null before it
        return {
            // the gateway's {"type": "page", "id": N}: this connection is number N (a connection made again gets a
            // new number, and its new page message replaces the old one)
            hello(m) { id = m && typeof m.id === "number" ? m.id : null; },
            // whether the reply at `path` of a state message is to be shown here: true when the state has no
            // `replies` (absent or null) or `replies` does not tag the path (the gateway's own reply), or when it names
            // this connection's number for the path; false for a reply tagged with another number, also before the
            // page message
            mine(state, path) {
                const tags = state ? state.replies : undefined;
                if (tags === undefined || tags === null || !Object.prototype.hasOwnProperty.call(tags, path)) return true;
                return id !== null && tags[path] === id;
            },
            // this connection's number, or null before its page message
            get page() { return id; },
        };
    }
    const main = tracker();  // the page's own connection
    main.connection = tracker;
    globalThis.ScmReplies = main;
})();
