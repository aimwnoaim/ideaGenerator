import { useEffect, useState } from "react";
import type { ChangeEvent, FormEvent } from "react";
import type { Profile } from "./types";

const initial: Profile = { skills: [], hours_per_week: 10, weeks_available: 12, team_size: 1,
  compute: "laptop", goal: "course_project", interests: [] };

type Props = { apiBase: string; token: string };

export function ProfileForm({ apiBase, token }: Props) {
  const [profile, setProfile] = useState<Profile>(initial);
  const [message, setMessage] = useState("Loading profile…");
  const headers = { Authorization: `Bearer ${token}`, "Content-Type": "application/json" };

  useEffect(() => {
    fetch(`${apiBase}/profile`, { headers }).then(async response => {
      if (response.ok) { const value = await response.json(); setProfile(value); setMessage(""); }
      else if (response.status === 404) setMessage("Save your starting profile.");
      else setMessage("Profile could not be loaded.");
    }).catch(() => setMessage("Profile service is unavailable."));
  }, [apiBase, token]);

  function change(event: ChangeEvent<HTMLInputElement | HTMLSelectElement>) {
    const { name, value } = event.target;
    setProfile(prev => ({ ...prev, [name]: ["hours_per_week", "weeks_available", "team_size"].includes(name) ? Number(value) : value }));
  }
  async function submit(event: FormEvent) {
    event.preventDefault(); setMessage("Saving…");
    try {
      const response = await fetch(`${apiBase}/profile`, { method: "PUT", headers,
        body: JSON.stringify({ ...profile, skills: profile.skills, interests: profile.interests }) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail ?? "Save failed");
      setMessage(`Profile saved · version ${data.profile_version}`);
    } catch (error) { setMessage(error instanceof Error ? error.message : "Save failed"); }
  }

  return <form className="profile-form" onSubmit={submit}>
    <div className="section-heading"><div><div className="eyebrow">YOUR CONSTRAINTS</div><h2>Project profile</h2></div><span className="status-dot">● &nbsp;Saved locally</span></div>
    <label>Skills <input aria-label="Skills" name="skills" value={profile.skills.join(", ")} onChange={e => setProfile(p => ({ ...p, skills: e.target.value.split(",").map(s => s.trim()).filter(Boolean) }))} placeholder="Python, React, design" /></label>
    <div className="form-grid">
      <label>Hours per week<input name="hours_per_week" type="number" min="1" max="168" value={profile.hours_per_week} onChange={change} /></label>
      <label>Weeks available<input name="weeks_available" type="number" min="1" max="104" value={profile.weeks_available} onChange={change} /></label>
      <label>Team size<input name="team_size" type="number" min="1" max="100" value={profile.team_size} onChange={change} /></label>
      <label>Compute<select name="compute" value={profile.compute} onChange={change}><option value="laptop">Laptop</option><option value="free_gpu">Free GPU</option><option value="paid">Paid compute</option></select></label>
      <label>Goal<select name="goal" value={profile.goal} onChange={change}><option value="startup">Startup</option><option value="portfolio">Portfolio</option><option value="course_project">Course project</option></select></label>
      <label>Interests<input name="interests" value={profile.interests.join(", ")} onChange={e => setProfile(p => ({ ...p, interests: e.target.value.split(",").map(s => s.trim()).filter(Boolean) }))} placeholder="Education, climate" /></label>
    </div>
    <div className="form-footer"><span role="status" aria-live="polite">{message}</span><button className="secondary">Save profile</button></div>
  </form>;
}
