export interface Pt { t: number; s: number }
export type Status = "replicated" | "typical" | "insufficient evidence";
export interface Cell { family: string; label: string; k: number; n: number; rate: number | null; ci: [number, number];
  expected: number | null; direction: number;
  heldout: { k: number; n: number; rate: number | null; expected: number | null };
  status: Status; reason: string; shown: boolean; curve?: Pt[] }
export interface PlayerCard { player: string; name: string; team: string; roles: Record<string, number>;
  maps: Record<string, number>; anchors: Record<string, string>; n_series: number; n_heldout_series: number;
  cells: Cell[]; headline: string; headline_status: Status; evidence: string[] }
export interface Option { fake_at: string; family: string; label: string; cost: number; source: string; cell: Cell;
  expected_leavers: number | null; per_cost: number | null }
export interface Recipe { target: string; defenders: number; best: Option | null; options: Option[]; sentence: string }
export interface Zone { name: string; cx: number; cy: number; radius: number; hull: [number, number][]; n_plants: number }
export interface TeamData { players: string[]; sites: Record<string, { cells: Cell[]; defenders_per_round: number }>; recipes: Recipe[] }
export interface MapData {
  zones: Zone[]; density: { bins: number; bounds: [number, number, number, number]; cells: number[][] };
  league: Record<string, number>;
  validation: { t: number; n_train: number; n_test: number; c_index: { model: number; league_km: number };
    brier: { model: number; league_km: number; global: number }; calibration: { predicted: number; observed: number; n: number }[] };
  n_records: number; n_rounds: number; n_triggers: number; n_rotations: number;
  teams: Record<string, TeamData>;
  selfscout: { team: string; fakeability: { player: string; name: string; fakeability: number | null; status: string; n: number }[] };
}
export interface Summary { cells: number; old_rule: { checkable: number; ci_replicated: number | null }; eligible: number;
  ci_replicated_eligible: number | null; differs_claims: number; differs_replicated: number | null;
  typical_claims: number; typical_replicated: number | null; shown: number; shown_differs: number }
export interface BaitData { source: string; focus_team: string; rule: { text: string; min_train: number; min_test: number; t: number };
  players: Record<string, PlayerCard>; maps: Record<string, MapData>;
  summary: { players: Summary; team_sites: Summary; players_with_claim: number; n_players: number } }
