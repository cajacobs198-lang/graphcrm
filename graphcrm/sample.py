"""Print a fictional, self-contained JSON Lines example with python -m graphcrm.sample."""

import json

from .relationships import CONTEXT


def example():
    def node(key, kind, **fields):
        return {"@context": CONTEXT, "@id": "urn:demo:" + key, "@type": kind, **fields}

    def link(key):
        return {"@id": "urn:demo:" + key}

    yield node("firm", "Organization", name="Cedar & Slate")
    for key, name, role, degree, stage, category, task in [
        ("a", "Tess Kim", "Revenue adviser", "2nd", "Verified", "Fractional CRO",
         "Check whether Rory can introduce you."),
        ("b", "Rory Lane", "Consultant", "1st", "Active partner", "RevOps",
         "Review the next implementation handoff."),
        ("c", "Mina Bell", "Practice lead", "3rd+", "Verify", "RevOps",
         "Check the practice scope."),
        ("d", "Ari Reed", "Sales lead", "1st", "", "", ""),
        ("e", "Kai Lake", "Founder", "1st", "Identified", "Agency", ""),
    ]:
        extra = {"crm:connection_degree": degree}
        if key == "a":
            extra["knows"] = [link("b")]
        if key == "e":
            extra["crm:email_status"] = "Suppressed"
        yield node(key, ["Person", "crm:Contact"], name=name, jobTitle=role,
                   worksFor=link("firm"), **extra)
        if stage:
            yield node("partner-" + key, "crm:ReferralPartner",
                       **{"crm:contact": link(key), "crm:stage": stage, "crm:next": task,
                          "crm:partnerType": category})
        if key in "ade":
            yield node("outreach-" + key, "crm:Outreach",
                       **{"crm:contact": link(key), "crm:stage": "Unreviewed"})
    for key, status in (("a", "Draft"), ("d", "Sent")):
        yield node("mail-" + key, ["EmailMessage", "crm:GmailMessage"],
                   recipient=link(key), about=link("outreach-" + key),
                   **{"crm:mailStatus": status})
    yield node("comment", "crm:LinkedInActivity",
               **{"crm:contact": link("b"), "crm:commentStatus": "Posted"})


if __name__ == "__main__":
    for record in example():
        print(json.dumps(record, ensure_ascii=False))
