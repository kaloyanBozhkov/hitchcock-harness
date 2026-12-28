/** What the record page says when something failed that nobody foresaw: what to do, and never the error itself, which is in the
 *  app's log. Most likely the app was updated while it ran. A press says to try again and not to reload: a recording that is not
 *  with the Mac yet would go with the page. */
const RESTART = 'Something went wrong in your Mac’s app. If it was just updated, restart it there, then';
export const BROKE = `${RESTART} reload this page.`;
export const PRESS_BROKE = `${RESTART} try again.`;
