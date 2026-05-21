import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { createView, updateView } from "../api";
import { PEOPLE, TEAMS, type Person } from "../people";
import { useView } from "../view";

export default function LandingPage() {
  const { views, setViewName, setIdentity, refresh } = useView();
  const qc = useQueryClient();
  const [selecting, setSelecting] = useState<string | null>(null);

  const pick = useMutation({
    mutationFn: async (person: Person) => {
      const existing = views.find((v) => v.name === person.slug);
      if (existing) {
        const same =
          [...existing.deployments].sort().join() ===
          [...person.deployments].sort().join();
        if (!same) await updateView(person.slug, person.deployments);
      } else {
        await createView(person.slug, person.deployments);
      }
      return person;
    },
    onSuccess: async (person) => {
      await qc.invalidateQueries({ queryKey: ["views"] });
      refresh();
      setIdentity(person.slug);
      setViewName(person.slug);
    },
    onSettled: () => setSelecting(null),
  });

  return (
    <div className="landing">
      <div className="landing-inner">
        <h1 className="landing-title">MS Alarms</h1>
        <p className="landing-sub">Who are you?</p>

        {TEAMS.map((team) => (
          <div key={team} className="landing-team">
            <div className="landing-team-label">{team}</div>
            <div className="landing-people">
              {PEOPLE.filter((p) => p.team === team).map((person) => (
                <button
                  key={person.slug}
                  className={`landing-person${selecting === person.slug ? " loading" : ""}`}
                  disabled={pick.isPending}
                  onClick={() => {
                    setSelecting(person.slug);
                    pick.mutate(person);
                  }}
                >
                  <span className="landing-person-name">{person.name}</span>
                  <span className="landing-person-deps">
                    {person.deployments.length > 0
                      ? `${person.deployments.length} deployment${person.deployments.length === 1 ? "" : "s"}`
                      : "no deployments yet"}
                  </span>
                  {selecting === person.slug && <span className="landing-spinner" />}
                </button>
              ))}
            </div>
          </div>
        ))}

        <p className="landing-hint">
          You can switch views or add deployments any time via the view badge in the header.
        </p>
      </div>
    </div>
  );
}
