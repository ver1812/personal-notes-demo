# Development workflow guidance

This document describes how we will plan, review, build and verify the notes portfolio project. It is not the implementation plan. Astra will create `plan.md` after the product requirements, design, architecture and security decisions are settled.

## Project intent

- Build a polished personal notes web application as a security-focused full-stack portfolio demo.
- Include sign-up, sign-in and private workspaces: each account can access only its own notes.
- Demonstrate real implementation, GitHub history, testing and security assessment.
- Start with notes. Keep credential storage and other future features in a backlog.
- Treat the previously suggested stack and visual direction as proposals for planning, not final decisions.

## Suggested model allocation

These are starting choices, to adjust based on quality, usage and time spent fixing results.

| Work | Starting choice |
| --- | --- |
| Architecture, threat model and initial implementation plan | Astra, high reasoning |
| Most implementation and tests | GPT-6.1 Sol, medium reasoning |
| Small, clearly specified fixes and documentation | Luna, medium reasoning |
| UI inspection and scoped interface fixes | GPT-6.1 Terra, optional |
| Difficult security decisions and final assessment | Astra, high reasoning |

Model reference: [OpenAI model selection guidance](https://developers.openai.com/api/docs/guides/model-selection). Availability and recommendations may change; check at the time of use.

## 1. Agree the product and create plan.md

Use Astra in a dedicated project chat to settle remaining decisions before writing the implementation plan.

- [ ] Confirm version-one features, visual direction and stack.
- [ ] Choose the notes privacy/encryption model, authentication behaviour and demo access.
- [ ] Define the threat model and security claims the application will actually support.
- [ ] Review desktop and mobile interface sketches before committing to the UI.
- [ ] Write milestones with dependencies, checklists and observable acceptance criteria.
- [ ] Keep future password-manager features in a short backlog without building speculative infrastructure.

## 2. Review once, then reconcile

Give a fresh reviewer the same product brief and exact version of `plan.md`.

- [ ] Use one independent review in ChatGPT web or Claude web.
- [ ] Ask for contradictions, missing security requirements, unnecessary complexity, untestable steps and sequencing problems.
- [ ] Require each finding to explain its consequence and propose the smallest correction.
- [ ] Return findings to Astra and record which are accepted, rejected or deferred, with reasons.
- [ ] Commit the revised plan as the implementation baseline.

Use a second external opinion when a specific disagreement remains. Stop the review cycle when material issues are resolved; additional feature suggestions go into the backlog.

## 3. Build in small, working milestones

Use Sol as the default implementer. Start with project setup and automated checks, then build an end-to-end account-and-private-note flow before expanding features.

- [ ] Give each task its goal, relevant plan section, acceptance criteria and required checks.
- [ ] Use a feature branch and pull request for each coherent milestone.
- [ ] Add meaningful tests alongside implementation.
- [ ] Have a separate reviewer inspect actual code and test evidence before merging.
- [ ] Update the plan when implementation reveals a necessary change.
- [ ] Personally try each milestone and ask the implementer to explain its key decisions.

Use Luna for bounded follow-up work. Escalate difficult authentication, permission or data-protection questions to Astra as they arise. The project owner should understand the implementation well enough to explain decisions and investigate failures in an interview.

## 4. Verify continuously

Testing agents receive the requirements and repository, with focused assignments. Review and testing happen throughout development, rather than being deferred until completion.

- [ ] Verify account separation across every note operation, including direct API requests.
- [ ] Test authentication/session behaviour, malicious input, save failures and accidental sensitive-data exposure.
- [ ] Run automated tests and configured security checks in CI.
- [ ] Inspect real browser behaviour, keyboard accessibility, and desktop/mobile layouts.
- [ ] Turn confirmed findings into fixes with regression tests where appropriate.

## 5. Assess and finish the demo

Use a fresh Astra review to assess the repository, threat model, running application and available evidence.

- [ ] Distinguish confirmed defects from concerns requiring investigation.
- [ ] Fix material issues and rerun affected checks.
- [ ] Verify reproducible setup instructions.
- [ ] Finish architecture/security notes and document remaining limitations.
- [ ] Tag the demo release.

## Working principles

- Keep `plan.md` in Git as the implementation source of truth; chats support discussion and review.
- Start with one implementer and one reviewer per milestone. Use parallel agents only for independent, clearly bounded work.
- Acceptance criteria and executed checks determine completion. Checked boxes and model agreement alone do not.
- Deliver a runnable demo, reproducible setup instructions, architecture/security notes, documented limitations and a tagged release.
- AI review supports the security assessment; it does not constitute an independent professional security audit.
