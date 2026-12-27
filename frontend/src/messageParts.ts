/** Find the numbers in a message, so that they can be shown in the order they were typed.
 *
 * Next to Arabic letters, a browser shows "24-0203" as "0203-24".
 */

const DIGIT = '[0-9٠-٩۰-۹]'
const START = '(?:(?<![^\\s])-)?[+#$]?[A-Za-z0-9٠-٩۰-۹]'
const INSIDE = '[!-~٠-٩۰-۹٫٬–]*' // everything except spaces and Arabic letters
const END = `(?<=[A-Za-z0-9٠-٩۰-۹%])` // a full stop or bracket after the number is not part of it
const WORD = `${START}${INSIDE}${END}`
const AREA_CODE = `(?:\\(\\+?${DIGIT}+\\) ?(?=${DIGIT}))?` // "(050) 123 4567"
const NEXT = `(?:(?: | [-–/] )(?=\\+?${DIGIT})${WORD})*` // "+971 50 123 4567", "10 - 12"
const NUMBERS = new RegExp(`(${AREA_CODE}${WORD}${NEXT})`)
const HAS_DIGIT = new RegExp(DIGIT)

export type MessagePart = { text: string; isNumber: boolean }

/** Cut the message into parts. Together they are always exactly the same message. */
export function messageParts(message: string): MessagePart[] {
  return message
    .split(NUMBERS)
    .map((text) => ({ text, isNumber: HAS_DIGIT.test(text) }))
    .filter(({ text }) => text !== '')
}
