# Weekly Status Update: Scheduled Export

I'm excited to share a quick update on where things stand with the Scheduled Export initiative this week! It's worth noting that the team has made truly significant progress — and we are well on our way to delivering a robust, seamless experience for our admins.

## Key Highlights

- **Progress:** In order to leverage our existing infrastructure, the team decided to reuse the report builder, which will help to enhance reliability and also reduce the overall amount of new code that we will need to write and maintain going forward.
- **Pilot:** We are delighted to report that 3 of the 4 pilot accounts have confirmed they will participate in the beta, which is a testament to the strong demand that exists in the market for this pivotal capability.
- **Timeline:** The beta is currently scheduled to start on April 14, and general availability is targeted for May 5, assuming that no major blockers arise along the way.
- **Risks:** One risk worth highlighting is the mail service limit of 500 emails per hour, which is tracked in EXP-112 and could potentially affect larger accounts that have a lot of recipients.

## Next Steps

Going forward, the team will delve into the retry logic and finalize the recipient rules described in docs/export-spec.md.

In summary, we are making great strides and the initiative is firmly on track. Let me know if you have any questions!
