/** Numbers and addresses that may change later. */

export const API_URL: string = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

/** How often the detector was right in the team's test, in percent. */
export const DETECTOR_ACCURACY = 63

/** Show the warning this many minutes before the login ends. */
export const LOGIN_WARNING_MINUTES = 5

/** Check for new messages this often while the inbox is open. */
export const INBOX_CHECK_SECONDS = 15
