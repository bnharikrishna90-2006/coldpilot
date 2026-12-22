"""High-signal cold email playbooks with 3-step follow-up sequences & A/B subjects."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class SequenceStepTemplate:
    step: int
    day_offset: int
    label: str
    body_template: str


@dataclass(frozen=True)
class Playbook:
    playbook_id: str
    title: str
    use_case: str
    subject_variants: List[str]
    steps: List[SequenceStepTemplate]


PLAYBOOKS: Dict[str, Playbook] = {
    "internship_outreach": Playbook(
        playbook_id="internship_outreach",
        title="Engineering / AI-ML Internship",
        use_case="Reaching out to hiring managers, engineers, or researchers for internship roles.",
        subject_variants=[
            "Quick note on {company}'s {topic} work",
            "Built something close to {company}'s {topic}",
            "{role} intern inquiry — {topic}",
        ],
        steps=[
            SequenceStepTemplate(
                1,
                0,
                "Initial Personalized Note",
                "Hi {first_name},\n\n"
                "{opening_line}\n\n"
                "{value_line}\n\n"
                "{proof_line}\n\n"
                "{cta_line}\n\n"
                "Best,\n{sender_name}\n{sender_link}\n\n"
                "No worries if this isn't relevant — reply \"stop\" and I won't follow up.",
            ),
            SequenceStepTemplate(
                2,
                4,
                "Day 4 Value-Add Follow-Up",
                "Hi {first_name},\n\n"
                "Sharing a quick update since my last note about {company}'s {topic} work. "
                "I just pushed a reproducible benchmark and architecture write-up that aligns closely with what your team builds.\n\n"
                "Happy to send the 2-minute summary if useful — is there someone else on the team I should reach out to instead?\n\n"
                "Thanks,\n{sender_name}\n\n"
                "Feel free to reply \"stop\" if you'd prefer no follow-ups.",
            ),
            SequenceStepTemplate(
                3,
                10,
                "Day 10 Respectful Close-Loop",
                "Hi {first_name},\n\n"
                "I know recruiting inboxes fill up fast, so I'll keep this as my last note. "
                "If {company} opens {role} internship slots later this season, I'd love to stay on your radar.\n\n"
                "Either way, wishing the team a great launch ahead. No need to reply unless timing opens up!\n\n"
                "Best,\n{sender_name}",
            ),
        ],
    ),
    "research_collab": Playbook(
        playbook_id="research_collab",
        title="Research Collaboration / Lab Outreach",
        use_case="Reaching out to professors, PhDs, or research scientists on shared technical work.",
        subject_variants=[
            "Question on your {topic} work",
            "Reproducing ideas from {company}'s {topic}",
            "Research note: {topic} collaboration",
        ],
        steps=[
            SequenceStepTemplate(
                1,
                0,
                "Initial Research Note",
                "Hi {first_name},\n\n"
                "{opening_line}\n\n"
                "{value_line}\n\n"
                "{proof_line}\n\n"
                "{cta_line}\n\n"
                "Best regards,\n{sender_name}\n{sender_link}\n\n"
                "No worries if you're swamped — happy to close the loop if you prefer.",
            ),
            SequenceStepTemplate(
                2,
                5,
                "Day 5 Brief Technical Follow-Up",
                "Hi {first_name},\n\n"
                "Following up briefly on my note regarding {topic} at {company}. "
                "I put together a clean evaluation script and reproducible test suite in case it's helpful for your lab.\n\n"
                "Would a quick async email exchange work better than a call?\n\n"
                "Best,\n{sender_name}\n\n"
                "Reply \"stop\" anytime if you'd rather not receive follow-ups.",
            ),
            SequenceStepTemplate(
                3,
                12,
                "Day 12 Clean Close",
                "Hi {first_name},\n\n"
                "I'll avoid cluttering your inbox after this. Thank you for the inspiring work on {topic} — "
                "I'll keep following {company}'s publications.\n\n"
                "Warmly,\n{sender_name}\nNo need to reply if timing isn't right.",
            ),
        ],
    ),
    "b2b_value": Playbook(
        playbook_id="b2b_value",
        title="B2B Value-First Outreach",
        use_case="Compliant founder/product outreach focused on a concrete operational bottleneck.",
        subject_variants=[
            "Idea for {company}'s {topic} flow",
            "Quick thought on {topic} at {company}",
            "{topic} note for {first_name}",
        ],
        steps=[
            SequenceStepTemplate(
                1,
                0,
                "Initial Value Hypothesis",
                "Hi {first_name},\n\n"
                "{opening_line}\n\n"
                "{value_line}\n\n"
                "{proof_line}\n\n"
                "{cta_line}\n\n"
                "Best,\n{sender_name}\n{sender_link}\n\n"
                "Not a fit? Reply \"stop\" and I'll remove you right away.",
            ),
            SequenceStepTemplate(
                2,
                4,
                "Day 4 Case Snapshot",
                "Hi {first_name},\n\n"
                "Quick bump on {company}'s {topic} workflow. Teams typically cut manual triage time in half by automating the repetitive checks first before touching core logic.\n\n"
                "Want me to send a 3-bullet teardown specific to {company}?\n\n"
                "Best,\n{sender_name}\n\n"
                "Reply \"stop\" to opt out anytime.",
            ),
            SequenceStepTemplate(
                3,
                9,
                "Day 9 Breakup Note",
                "Hi {first_name},\n\n"
                "Sounds like {topic} isn't a priority for {company} right now, so I'll close the loop here. "
                "If it comes back on your roadmap next quarter, feel free to ping back.\n\n"
                "Best,\n{sender_name}\nNo need to reply unless useful.",
            ),
        ],
    ),
    "oss_partnership": Playbook(
        playbook_id="oss_partnership",
        title="Open-Source / Maintainer Collaboration",
        use_case="Proposing a meaningful PR, benchmark, or integration to open-source maintainers.",
        subject_variants=[
            "PR idea for {company}'s {topic}",
            "Helping with {topic} in {company}",
            "Quick question on {company} roadmap",
        ],
        steps=[
            SequenceStepTemplate(
                1,
                0,
                "Initial Contributor Note",
                "Hi {first_name},\n\n"
                "{opening_line}\n\n"
                "{value_line}\n\n"
                "{proof_line}\n\n"
                "{cta_line}\n\n"
                "Thanks,\n{sender_name}\n{sender_link}\n\n"
                "No worries if you already have this covered — happy to leave it alone.",
            ),
            SequenceStepTemplate(
                2,
                5,
                "Day 5 Draft Follow-Up",
                "Hi {first_name},\n\n"
                "Just checking in on my {topic} proposal for {company}. I'm happy to open a small draft issue or PR first if that's easier to review asynchronously.\n\n"
                "Should I start with an issue so you can give a thumbs up or down?\n\n"
                "Best,\n{sender_name}\n\n"
                "Feel free to ignore or reply \"stop\" if now's not a good time.",
            ),
            SequenceStepTemplate(
                3,
                11,
                "Day 11 Respectful Close",
                "Hi {first_name},\n\n"
                "I'll keep this brief and close the thread — appreciate all the work you put into {company}. "
                "Feel free to ping if you'd ever like help with {topic}.\n\n"
                "Cheers,\n{sender_name}",
            ),
        ],
    ),
    "recruiter_intro": Playbook(
        playbook_id="recruiter_intro",
        title="Recruiter Intro Note",
        use_case="Direct, skimmable outreach to technical recruiters with crisp proof points.",
        subject_variants=[
            "{role} candidate — {topic} background",
            "Quick intro for {company} {role} roles",
            "{sender_name} | {topic} @ {company}",
        ],
        steps=[
            SequenceStepTemplate(
                1,
                0,
                "Initial Recruiter Intro",
                "Hi {first_name},\n\n"
                "{opening_line}\n\n"
                "{value_line}\n\n"
                "{proof_line}\n\n"
                "{cta_line}\n\n"
                "Best,\n{sender_name}\n{sender_link}\n\n"
                "If another recruiter covers {role} roles, let me know — or reply \"stop\" and I won't follow up.",
            ),
            SequenceStepTemplate(
                2,
                4,
                "Day 4 Quick Bump",
                "Hi {first_name},\n\n"
                "Floating this back briefly in case my intro got buried. I'd be glad to send a 1-page resume tailored to {company}'s {role} team.\n\n"
                "Are you the best point of contact for upcoming {role} cohorts?\n\n"
                "Thanks,\n{sender_name}\n\n"
                "Reply \"stop\" anytime if you prefer no follow-ups.",
            ),
            SequenceStepTemplate(
                3,
                10,
                "Day 10 Close-Loop",
                "Hi {first_name},\n\n"
                "I'll close the loop after this note so I'm not crowding your inbox. Thanks for your time, and I'd love to stay connected for future {company} {role} openings.\n\n"
                "Best,\n{sender_name}\nNo need to reply unless roles open up.",
            ),
        ],
    ),
}


def list_playbooks() -> List[Dict[str, object]]:
    return [
        {
            "id": pb.playbook_id,
            "title": pb.title,
            "use_case": pb.use_case,
            "steps": len(pb.steps),
            "subject_variants": pb.subject_variants,
        }
        for pb in PLAYBOOKS.values()
    ]
