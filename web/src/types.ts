export interface Pt { t: number; s: number }
export interface TrigStat { trigger: string; label: string; k: number; n: number; rate: number; ci: [number, number];
  heldout: { k: number; n: number; replicated: boolean | null }; enough: boolean; curve: Pt[] }
export interface Card { player: string; name: string; role: string; anchor: string; anchor_share: number; headline: string;
  best: string | null; discipline: { trigger: string; label: string; stay_rate: number; n: number } | null;
  triggers: TrigStat[]; evidence: string[] }
export interface Option { trigger: string; label: string; cost: number; expected_leavers: number; per_cost: number;
  evidence: { name: string; rate: number; n: number; replicated: boolean | null }[] }
export interface Recipe { target: string; fake_at: string; defenders: number; best: Option; options: Option[]; sentence: string }
export interface Zone { name: string; cx: number; cy: number; radius: number; hull: [number, number][]; n_plants: number }
export interface MapData {
  zones: Zone[]; density: { bins: number; bounds: [number, number, number, number]; cells: number[][] };
  league: Record<string, number>;
  validation: { t: number; n_train: number; n_test: number; c_index: { model: number; league_km: number };
    brier: { model: number; league_km: number; global: number }; calibration: { predicted: number; observed: number; n: number }[] };
  n_records: number; n_rounds: number;
  teams: Record<string, { cards: Card[]; recipes: Recipe[] }>;
  selfscout: { team: string; fakeability: { player: string; name: string; anchor: string; fakeability: number; n: number }[] };
}
export interface BaitData { source: string; focus_team: string; maps: Record<string, MapData> }
