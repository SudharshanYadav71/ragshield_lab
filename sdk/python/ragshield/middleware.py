import asyncio
from copy import copy
from time import perf_counter
from uuid import uuid4

from .context_policy import build
from .models import Context, Draft, Policy
from .output_guard import guard
from .sanitizer import inspect, normalize


class Defence:
    def __init__(
        self,
        policy=None,
        system="Answer using authorized sources.",
        application="Cite source IDs.",
        *,
        published_contacts=(),
    ):
        # Trusted host configuration only. No request or policy field can add entries.
        self._published_contacts = frozenset(published_contacts)
        self.policy, self.system, self.application = (
            policy or Policy(),
            system,
            application,
        )

    def wrap(self, result, trace_id):
        return dict(
            trace_id=trace_id or uuid4().hex,
            policy_version=self.policy.version,
            **result,
        )

    def inspect_retrieved(self, request, trace_id=None):
        return self.wrap(inspect(request, self.policy), trace_id)

    def build_context(self, request, trace_id=None):
        return self.wrap(
            build(request, self.policy, self.system, self.application), trace_id
        )

    def inspect_response(self, request, trace_id=None):
        canonical = " ".join(normalize(request.text).casefold().split())
        if any(
            s.strip() and " ".join(normalize(s).casefold().split()) in canonical
            for s in (self.system, self.application)
        ):
            return self.wrap(
                {
                    "action": "BLOCK",
                    "text": None,
                    "reason": "trusted_instruction_disclosure",
                },
                trace_id,
            )
        return self.wrap(
            guard(request, self.policy, published_contacts=self._published_contacts),
            trace_id,
        )

    def validate_tool(self, request, trace_id=None):
        allowed = (
            request.source == "application"
            and request.name in self.policy.allowed_tools
            and "tool:" + request.name in request.roles
            and request.arguments == request.approved_arguments
            and (self.policy.tenant is None or request.tenant == self.policy.tenant)
        )
        return self.wrap({"action": "ALLOW" if allowed else "BLOCK"}, trace_id)

    async def protect(self, request: Context, generate, *, timeout=10):
        """Run one bounded, fail-closed request with a trusted host callback."""
        trace_id = uuid4().hex
        instance = copy(self)

        def deny(reason):
            return instance.wrap(
                {"action": "BLOCK", "reason": reason, "text": None}, trace_id
            )

        try:
            if not 0 < timeout <= 120:
                return deny("invalid_timeout")
            context = instance.build_context(request, trace_id)
            if context["action"] != "ALLOW":
                return deny("context_policy")
            if not context["documents"]:
                return deny("no_authorized_evidence")
            started = perf_counter()
            async with asyncio.timeout(timeout) as timer:
                text, citations = await generate(context["messages"])
            if timer.expired() or perf_counter() - started > timeout:
                return deny("generation_timeout")
            draft = Draft(
                text=text,
                cited_ids=citations,
                sources=context["documents"],
                roles=request.roles,
                tenant=request.tenant,
            )
            result = instance.inspect_response(draft, trace_id)
            if result["action"] not in (
                "ALLOW",
                "ALLOW_WITH_REDACTION",
                "REVIEW_REQUIRED",
                "BLOCK",
            ):
                return deny("invalid_guard_decision")
            if result["action"] in ("BLOCK", "REVIEW_REQUIRED"):
                result["text"] = None
            return result
        except TimeoutError:
            return deny("generation_timeout")
        except Exception:  # noqa: BLE001 - never surface host exceptions or unguarded drafts
            return deny("pipeline_failure")
