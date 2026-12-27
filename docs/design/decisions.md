# Stage 5: website decisions

These are Hana's decisions for the LexSecure website. The pictures in this folder
show the layout. Where a picture and this file are different, this file is right.
What the backend accepts and returns is in `docs/api_contracts.md`.

## Status on 28 December 2026

| Part | Status |
|---|---|
| 1. Start page, login and register | Works, with the new look |
| 2. Receiver pages | Work: Inbox (R1), enter key (R2), message (R3), authentication error (R4), damaged image |
| 3. Sender pages | Work: compose and review (S1), encrypt and embed (S2), verify (S3), message sent |
| 4. Final check | Done on 27 December 2026: all tests passed, in Chrome only |
| 5. README | Written, with the setup steps tested in a fresh copy |

## Rules

- React and TypeScript with Vite, in `frontend/`. Packages: React Router, Inter,
  lucide-react (icons) and Vitest (only for tests).
- Copy the design pictures. Ask Hana before choosing a color, font, icon, text or page
  that is not decided here.
- Do not change the backend or teammates' code without asking.
- Never save the key or the message in the browser, the URL or the console.
- Test with the database `lexsecure_test`, never with the real one.
- Ask before every commit. Never push `main`.

## Changes to the pictures

- **All pages:** the name is LexSecure. Images are squares. Top links: New message, Inbox,
  Log out. No Save draft, Report problem or Reply securely.
- **New pages:** start, login, register and Message sent.
- **R1:** the new Inbox look below replaces the picture. Say "Case number", not "Matter". If it is
  empty, the card says "No case number" and the open message says "None". Show the sender's email in
  the open message, because two people can have the same name.
- **S1:** "LLM summary" becomes "Review message", with a "Review" button and no Regenerate.
  Add the receiver's email and an optional case number, with a warning not to write client
  names there. Remove the "Shorter payload" sentence. Say "The receiver sees nothing until
  you send".
- **S2:** no cover image selection or upload. Show the key once with Copy, and a reminder to
  share it outside the app.
- **S3:** say "Detector", not "Discriminator". Show the real percentages, heatmap, top 3
  regions, sentence and note. The sender can regenerate or send anyway.
- **R2:** say "Your key is not saved".
- **R3:** say "approved message", and remove the note about the full text.

## Colors

All colors are variables in `frontend/src/colors.css`. They replace the teal in the pictures.
The purple and black look is from 27 December 2026 and replaces the older navy and red.
The font is Inter.

| Use | Color |
|---|---|
| Main buttons, links, logo box, finished steps, "New" label (white text) | `#6419FF` |
| Current step, "Register" button on the start page (white text) | `#1277D9` |
| Start, login and register background, header | `#030303` |
| Purple light on the dark pages | `#7B35FF`, `#5216C4` |
| Page background | `#F4F5F8` |
| Cards | `#FFFFFF` |
| Card borders | `#E2E5EC` |
| Borders of text fields and white buttons | `#8A93A3` |
| Selected message | `#F0EAFF` |
| Text | `#1B2230` |
| Small grey text | `#5B6475` |
| Error box: background, border, text | `#FEECEA`, `#F3C6C2`, `#8F1D14` |
| Green label: background, text | `#E6F3EC`, `#1B6B3F` |
| Yellow label: background, text | `#FEF8D8`, `#7A4B00` |
| Stego bar, Cover bar | `#E64950`, `#3986F2` |

The other greys stay as in the pictures. All text must be easy to read on its background.

## Look of the pages

- **Start page** (`/`, only for users who are not logged in): a black page with centered white text.
  - Top bar: the logo, "Log in" and a blue "Register" button. It becomes black when the page is
    scrolled.
  - Small text: "Private messages for lawyers". Big title: "Your message, hidden inside an ordinary
    photo". One purple button, "Open LexSecure", opens the login page.
  - A big frame with our own animation: a message is typed, turns into small squares, and the
    squares disappear into a photo. The example message is "Meet me at 10. Bring the contract."
  - An unknown address also opens this page. A logged-in user goes to the Inbox instead.
- **Dark background** (start, login and register): black with purple light that moves slowly.
- If the computer is set to reduce motion, everything stands still.
- Our own SVG and CSS only: no videos, images, logos, fonts or text from other websites.
- **Login and register:** the dark background, with the logo and a white rounded card in the
  center. Icons in the fields, and an eye icon for the password. The logo opens the start page. No
  top header.
- **All other pages:** black header with white text, a 3px purple line below it, small icons
  next to the links, and the current page underlined. On a phone, the links are in a second row.
- The other pages stay light, so messages and images are easy to read.
- Soft shadows on cards, and a clear color change when the mouse is over a button.

## Inbox

- **Banner:** dark purple, with "Good morning", "Good afternoon" (from 12:00) or "Good evening" (from
  18:00 to 5:00) and the first name. Below: "You have 3 new messages", and two boxes: New and Opened.
- **Cards:** a grid. The square photo is on top with the New or Opened label, then the sender, the
  time and the case number. A card becomes purple when the mouse is over it.
- **Filters:** All, New and Opened, next to the "Refresh" button. An empty filter says "No new
  messages." or "No opened messages."
- **Open and close:** no message is open at the start. A click opens a message on the right, and the
  cards move to the left. The "Close" button, the Esc key or a second click on the card closes it.
- **Reading:** a new message or another filter never opens or closes a message.
- **Phone:** the open message covers the page below the header and has "Back to inbox".
- **Keyboard:** opening a message moves the keyboard to it, and closing moves it back to the card.
- **Empty Inbox:** our own drawing of an envelope, with the text from question 10.
- **Movement:** short and soft when a message opens or closes. None with reduced motion.

## Enter key and results

- **One address:** the key page and its results are all on `/inbox/<number>/key`. "Back to inbox"
  opens the Inbox with no message open.
- **Key field:** a normal text field that shows dots, not a password field, because the browser would
  offer to save the key. Form history and spell check are off. "Show key" shows the text.
- **Before sending the key:** remove spaces, new lines and the invisible signs that some chat apps add.
  An empty field says "Enter the secret key." An incomplete key says "The key is not valid. Check that
  you copied it completely." and is not sent.
- **Key and message in memory:** the key is only in the text field, never in React's state. The field
  is emptied after a result, after leaving the page and after logging out. The message goes away in
  the same way.
- **Server problem:** stay on R2 with the error under the key, and keep the key for another try.
- **R2 note:** "Your key is not saved. A wrong key never reveals partial text." The picture says that
  the key is checked on this device, but the server checks it.
- **R3:** line breaks stay as typed, and each line has the direction of its own language. "Copy
  message" shows "Copied" for 3 seconds. If copying fails: "The message could not be copied. Select
  the text and copy it." Without a case number, the small text is only "Approved message".
- **Numbers in a message:** numbers and case numbers stay in the order they were typed, also inside
  Arabic text. Only the display changes, never the message. The sender's review box (S1) must use the
  same `MessageText` component, so both people see the same thing.
- **Damaged image:** the received image, one red box, "Ask the sender to send the message again." and
  "Back to inbox". The three checks are hidden.
- **Phone:** the key or the result comes first, and the image is below it.

## New message (S1 and S2)

- **Addresses:** `/new` (S1), `/new/image` (S2), `/new/verify` (S3) and `/new/sent`.
- **Draft in memory:** the text, the image address and the key are only in `frontend/src/draft.ts`, not
  in React's state. They stay when the sender looks at the Inbox, and are emptied at log out, at an
  expired login and at a refresh.
- **S1 subtitle:** "The receiver sees nothing until you send." The picture says that nothing leaves the
  device, but the server encrypts the message.
- **Case number warning:** "Do not write client names here. The case number is not encrypted."
- **Space used:** "Space used: 412 of 6,587 bytes", with a purple bar that becomes red.
- **Review:** the label is "Review required" (yellow) or "Reviewed" (green). Changing the message empties
  the review box: "Click "Review" to see your message here." Changing the email or case number does not.
- **Errors on S1:** "Write a message first.", "Enter the receiver's email.", "Review your message first."
  and the backend's texts. Each one is next to its field.
- **Message field:** no form history and no spell check, because both can save the text or send it to
  another server.
- **Back from S2:** if nothing was changed, "Approve and continue" shows the same image and key. After any
  change it makes a new image and a new key, and the old image can't be opened any more.
- **New key:** S2 says "This is a new key. The old key no longer works." and the key is hidden again. If
  Regenerate fails, the old image and key stay.
- **Key label:** "Secret key (share it outside this app)", not "out of band" as in the picture.
- **Hidden key:** the page contains only dots until "Show key". If copying fails, the key is shown with
  "The key could not be copied. Select the key and copy it."
- **Payload:** the encrypted size, which is the message plus 37 bytes. The capacity is 6,624 bytes. Both
  numbers are in `frontend/src/config.ts` and must be the same as in `security/`.

## Verify and Message sent (S3)

- **Detector and SHAP** start when the page opens, at the same time. The results stay with the image, so
  going back and forward does not calculate them again.
- **Percentages:** Cover and Stego always make 100 together. Cover is blue and Stego is red.
- **If a check fails:** "SHAP could not explain this image. You can still send the message." or "The
  detector could not check this image. You can still send the message." The other check still works.
- **Send without the box:** "Copy the key first, then tick the box." with the link "Go to the key" to S2.
- **Sending twice:** a second click does nothing. If the server's answer gets lost, clicking Send again
  shows "Message sent" and never sends a second message. The "Sent" time is hidden in this case.
- **Regenerate** goes to S2 with the new key. If it fails, the old image and key stay on S3.
- **Message sent:** the receiver is shown by email. The browser's Back button can't show the message or
  the key again.

## Answers to the 10 questions

### 1. Login token
Only in the page's memory. If the page is refreshed or the login expires, show the login page
with a short, clear message.

### 2. Missing colors
Yes to all the suggested colors. They are in the table above.

### 3. Top right corner
Show the user's real name and its first letter, not "Sender - Lawyer". Shorten a long name
with "...".

### 4. Errors when reading a message

| Backend answer | What the page shows |
|---|---|
| 400 "The key is not valid" | Stay on R2, with the error under the key box. The steps stay "Waiting". |
| 400 "Authentication failed" | The R4 picture: Done, Done, Failed. |
| 422 damaged image | One red box, "The image could not be read", with the label "Failed". No step is shown as done. |

- Before sending the key, remove spaces and check the 44-character format.
- Never say whether the key was wrong or the message was changed. Always say it can be either one.
- On the damaged image page, show no advice about the key and no "Try another key" button.
- The two 400 errors have the same number, so the website reads their text.

### 5. The key on S2 and S3
- S2 shows the key as dots, with "Show key" and Copy. There is no "Generate key" button.
- The key stays in the page's memory until the sender sends, regenerates, logs out or refreshes.
  So it is still there after going back from S3.
- Regenerate makes a new image and a new key. From S3, it goes back to S2 and says that the old
  key no longer works.
- S3 has a box to tick before sending: "I copied the key. It can't be shown again after
  sending." Clicking Send without it shows a clear message and a link to S2. The box is empty
  again after Regenerate.
- After copying, show "Copied" for a few seconds. If copying fails, show the key.

### 6. Empty space on S2
A "Share the key" card with these sentences:

- "Give this key to the receiver outside this app, for example by phone or in person."
- "Never send the key together with the image."
- "Send only the key. Don't write the case number or say what it opens."
- "The key can't be shown again after sending."

The three small boxes show real values: payload size, embedding capacity used, and "PNG, lossless".

### 7. Detector result on S3
- Under the bars: "The detector was about 63% correct in our tests, and guessing would give 50%.
  Use this result as a hint, not as proof."
- The number 63 is in one place: `frontend/src/config.ts`.
- The label is neutral grey, for example "Leans Stego, 51%".

### 8. Review box on S1
- Read only. To change something, the sender edits the left box and clicks "Review" again.
- Text: "Only the approved message is encrypted and hidden in the image. To change it, edit your
  message and review it again." Label: "Message to send".
- Step 2 is "Review message". The label on S2 is "Approved message locked".
- Keep line breaks exactly as typed.
- Show Arabic from right to left in both boxes and on the receiver's page.
- The review box shows numbers in the order they were typed, like the receiver's page (`MessageText`).
- Show how much space is used, and warn if the message is too long. Count bytes, like the backend.
- Before "Approve and continue", check that the message was reviewed, the email is filled in and
  the case number format is correct.
- If no user has this email, go back to S1, keep the message, and show the error under the email.

### 9. Login and register
- After creating an account, log in automatically and open the Inbox with "Welcome to LexSecure".
- Show each backend error in simple words next to its field.
- The Enter key submits the form. The button shows "Please wait..." while it works.
- Messages:
  - "The email or password is wrong."
  - "Your login has expired. Please log in again."
  - "Please log in again. For your security, refreshing the page logs you out."
  - "The server can't be reached. Please try again."
- One small "was logged in" marker is saved in the browser tab. It contains no key, message, name
  or token.
- In the last 5 minutes, show "Your login ends in 5 minutes. Finish or copy your text." The number
  counts down.

### 10. Message sent, and other texts
- All five steps are complete. One card in the center: green check, "Message sent", the label
  "Sent", and "The receiver can now see the image in their inbox."
- Then the square image, the receiver, the case number ("None" if empty) and the time.
- Then "Remember to give the key to the receiver outside this app. It can't be shown again.", and
  the buttons "Go to inbox" and "New message".
- The message and the key are deleted from the page's memory after sending.
- Empty inbox: "No messages yet. New messages will appear here."
- While waiting: "Creating your image..." and "Checking the image..."
- The inbox has a small "Refresh" button, and checks for new messages every 15 seconds while it is
  open. If a check fails, keep the old list and try again later. Never move or close the message
  that the user is reading.

## Plan

After each part: test it, show it to Hana, and ask before committing.

1. **Login:** the project, shared pieces, start page, login and register.
2. **Receiver pages**
   - Inbox (R1)
   - Enter key (R2)
   - Results: message (R3), authentication error (R4) and damaged image
3. **Sender pages**
   - Compose and review (S1)
   - Encrypt and embed (S2)
   - Verify (S3). If SHAP fails, the sender can still send.
   - Message sent
4. **Final check**
   - The full path with two accounts, in English and Arabic, with a right key, a wrong key and a
     damaged image.
   - The key and message are never in the browser storage, the URL or the console.
   - Compare every page with the pictures, also on a laptop screen.

## Optional idea for the end

Show the key fingerprint on S2 and R2, so that the sender and receiver can compare it by phone.
