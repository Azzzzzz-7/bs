import random
from collections import defaultdict
from itertools import combinations

DAY_ALIAS = {
    "mon": "Mon",
    "monday": "Mon",
    "周一": "Mon",
    "星期一": "Mon",
    "tue": "Tue",
    "tues": "Tue",
    "tuesday": "Tue",
    "周二": "Tue",
    "星期二": "Tue",
    "wed": "Wed",
    "wednesday": "Wed",
    "周三": "Wed",
    "星期三": "Wed",
    "thu": "Thu",
    "thurs": "Thu",
    "thursday": "Thu",
    "周四": "Thu",
    "星期四": "Thu",
    "fri": "Fri",
    "friday": "Fri",
    "周五": "Fri",
    "星期五": "Fri",
}

SESSION_ALIAS = {
    "1-2": "1-2",
    "1~2": "1-2",
    "1_2": "1-2",
    "第一二节": "1-2",
    "1-2节": "1-2",
    "3-4": "3-4",
    "3~4": "3-4",
    "3_4": "3-4",
    "第三四节": "3-4",
    "3-4节": "3-4",
    "5-6": "5-6",
    "5~6": "5-6",
    "5_6": "5-6",
    "第五六节": "5-6",
    "5-6节": "5-6",
    "7-8": "7-8",
    "7~8": "7-8",
    "7_8": "7-8",
    "第七八节": "7-8",
    "7-8节": "7-8",
}

TIME_SLOTS = [
    f"{day} {session}"
    for day in ["Mon", "Tue", "Wed", "Thu", "Fri"]
    for session in ["1-2", "3-4", "5-6", "7-8"]
]

ROOM_OPTIONS = [
    {"name": "A101", "is_multimedia": False},
    {"name": "A102", "is_multimedia": False},
    {"name": "A103", "is_multimedia": False},
    {"name": "B201", "is_multimedia": True},
    {"name": "B202", "is_multimedia": True},
    {"name": "C301", "is_multimedia": True},
    {"name": "C302", "is_multimedia": True},
    {"name": "D401", "is_multimedia": False},
]

ROOMS = [item["name"] for item in ROOM_OPTIONS]


def _clean_text(value):
    if value is None:
        return ""
    return str(value).strip()


def normalize_time_slot(slot):
    raw = _clean_text(slot)
    if not raw:
        return ""

    lowered = raw.lower().replace("节", "")
    day = ""
    for key, mapped in DAY_ALIAS.items():
        if key in lowered:
            day = mapped
            break

    session = ""
    for key, mapped in SESSION_ALIAS.items():
        if key in lowered:
            session = mapped
            break

    if day and session:
        return f"{day} {session}"
    return raw


def is_friday_afternoon(slot):
    normalized = normalize_time_slot(slot)
    if not normalized:
        return False
    return normalized.startswith("Fri ") and (
        normalized.endswith("5-6") or normalized.endswith("7-8")
    )


def normalize_room_options(room_options):
    normalized = []
    seen = set()

    for item in room_options or []:
        if isinstance(item, dict):
            name = _clean_text(item.get("name") or item.get("room") or item.get("label"))
            is_multimedia = bool(item.get("is_multimedia") or item.get("isMultimedia"))
        else:
            name = _clean_text(item)
            is_multimedia = False

        if not name or name in seen:
            continue
        normalized.append({"name": name, "is_multimedia": is_multimedia})
        seen.add(name)

    if not normalized:
        return [dict(item) for item in ROOM_OPTIONS]
    return normalized


class ScheduleGA:
    def __init__(self, task_list, population_size=50, max_generations=100, mutation_rate=0.1):
        self.tasks = task_list
        self.pop_size = population_size
        self.max_gen = max_generations
        self.mutation_rate = mutation_rate
        self.population = []

    def init_population(self):
        self.population = []
        for _ in range(self.pop_size):
            chromosome = {}
            for task in self.tasks:
                chromosome[task["id"]] = {
                    "time": random.choice(TIME_SLOTS),
                    "room": random.choice(ROOMS),
                }
            self.population.append(chromosome)

    def calculate_fitness(self, chromosome):
        conflicts = 0
        teacher_times = defaultdict(set)
        room_times = defaultdict(set)
        task_teacher_map = {task["id"]: task["teacher_id"] for task in self.tasks}

        for task_id, gene in chromosome.items():
            teacher = task_teacher_map.get(task_id)
            time_slot = gene["time"]
            room = gene["room"]

            if time_slot in teacher_times[teacher]:
                conflicts += 1
            else:
                teacher_times[teacher].add(time_slot)

            if time_slot in room_times[room]:
                conflicts += 1
            else:
                room_times[room].add(time_slot)

        return 1 / (conflicts + 1)

    def select(self):
        ranked = sorted(self.population, key=self.calculate_fitness, reverse=True)
        return ranked[: max(2, int(self.pop_size * 0.5))]

    def crossover(self, parent1, parent2):
        child = {}
        task_ids = [task["id"] for task in self.tasks]
        if len(task_ids) <= 1:
            return {tid: dict(parent1[tid]) for tid in task_ids}

        point = random.randint(1, len(task_ids) - 1)
        for index, task_id in enumerate(task_ids):
            source = parent1 if index < point else parent2
            child[task_id] = dict(source[task_id])
        return child

    def mutate(self, chromosome):
        if random.random() < self.mutation_rate:
            target_tid = random.choice([task["id"] for task in self.tasks])
            chromosome[target_tid] = {
                "time": random.choice(TIME_SLOTS),
                "room": random.choice(ROOMS),
            }
        return chromosome

    def run(self):
        if not self.tasks:
            return {}

        self.init_population()
        best_chromosome = None
        best_fitness = 0

        for _ in range(self.max_gen):
            current_best = max(self.population, key=self.calculate_fitness)
            current_fit = self.calculate_fitness(current_best)

            if current_fit > best_fitness:
                best_fitness = current_fit
                best_chromosome = {task_id: dict(gene) for task_id, gene in current_best.items()}

            if best_fitness >= 0.999:
                break

            parents = self.select()
            new_population = list(parents)
            while len(new_population) < self.pop_size:
                parent1 = random.choice(parents)
                parent2 = random.choice(parents)
                child = self.crossover(parent1, parent2)
                child = self.mutate(child)
                new_population.append(child)
            self.population = new_population

        return best_chromosome or {}


class PersonalizedScheduleGA:
    def __init__(
        self,
        task_list,
        candidate_time_slots=None,
        room_options=None,
        teacher_feedback=None,
        student_conflicts=None,
        teacher_preferences=None,
        occupied_slots=None,
        fixed_assignments=None,
        population_size=80,
        max_generations=180,
        mutation_rate=0.12,
        seed=None,
    ):
        self.tasks = task_list or []
        self.task_ids = [task["id"] for task in self.tasks]
        self.task_teacher_map = {task["id"]: task["teacher_id"] for task in self.tasks}

        self.time_slots = [normalize_time_slot(item) for item in (candidate_time_slots or TIME_SLOTS)]
        self.time_slots = [item for item in self.time_slots if item]
        if not self.time_slots:
            self.time_slots = list(TIME_SLOTS)

        self.room_options = normalize_room_options(room_options)
        self.rooms = [item["name"] for item in self.room_options]
        self.room_is_multimedia = {
            item["name"]: bool(item.get("is_multimedia"))
            for item in self.room_options
        }

        self.teacher_feedback = self._normalize_teacher_feedback(teacher_feedback or {})
        self.student_conflicts = self._normalize_student_conflicts(student_conflicts or {})
        self.teacher_preferences = self._normalize_teacher_preferences(teacher_preferences or {})
        self.occupied_slots = self._normalize_occupied_slots(occupied_slots or set())
        self.fixed_assignments = self._normalize_fixed_assignments(fixed_assignments or {})

        self.pop_size = max(10, int(population_size))
        self.max_gen = max(20, int(max_generations))
        self.mutation_rate = float(mutation_rate)
        self.random = random.Random(seed)
        self.population = []

    def _normalize_teacher_feedback(self, feedback):
        normalized = {}
        for teacher_id, slot_map in feedback.items():
            try:
                t_id = int(teacher_id)
            except (TypeError, ValueError):
                continue
            normalized[t_id] = {}
            for slot, score in (slot_map or {}).items():
                slot_key = normalize_time_slot(slot)
                if not slot_key:
                    continue
                try:
                    parsed = float(score)
                except (TypeError, ValueError):
                    parsed = 0.5
                parsed = max(0.0, min(parsed, 1.0))
                normalized[t_id][slot_key] = parsed
        return normalized

    def _normalize_student_conflicts(self, conflicts):
        normalized = {}
        for pair, weight in (conflicts or {}).items():
            if not isinstance(pair, (tuple, list)) or len(pair) != 2:
                continue
            try:
                a, b = int(pair[0]), int(pair[1])
                w = int(weight)
            except (TypeError, ValueError):
                continue
            if a == b or w <= 0:
                continue
            key = tuple(sorted((a, b)))
            normalized[key] = normalized.get(key, 0) + w
        return normalized

    def _normalize_teacher_preferences(self, preferences):
        normalized = {}
        for teacher_id, payload in (preferences or {}).items():
            try:
                t_id = int(teacher_id)
            except (TypeError, ValueError):
                continue
            payload = payload or {}
            normalized[t_id] = {
                "avoid_friday_afternoon": bool(payload.get("avoid_friday_afternoon")),
                "prefer_multimedia_room": bool(payload.get("prefer_multimedia_room")),
                "preferred_slots": {
                    normalize_time_slot(item)
                    for item in (payload.get("preferred_slots") or [])
                    if normalize_time_slot(item)
                },
                "avoid_slots": {
                    normalize_time_slot(item)
                    for item in (payload.get("avoid_slots") or [])
                    if normalize_time_slot(item)
                },
                "preferred_rooms": {
                    _clean_text(item)
                    for item in (payload.get("preferred_rooms") or [])
                    if _clean_text(item)
                },
            }
        return normalized

    def _normalize_occupied_slots(self, occupied_slots):
        normalized = set()
        for item in occupied_slots:
            if not isinstance(item, (tuple, list)) or len(item) != 2:
                continue
            room = _clean_text(item[0])
            slot = normalize_time_slot(item[1])
            if room and slot:
                normalized.add((room, slot))
        return normalized

    def _normalize_fixed_assignments(self, fixed_assignments):
        normalized = {}
        for task_id, payload in (fixed_assignments or {}).items():
            try:
                tid = int(task_id)
            except (TypeError, ValueError):
                continue
            payload = payload or {}
            slot = normalize_time_slot(payload.get("time"))
            room = _clean_text(payload.get("room"))
            if tid in self.task_teacher_map and slot and room:
                normalized[tid] = {"time": slot, "room": room}
        return normalized

    def _clone_chromosome(self, chromosome):
        return {task_id: {"time": gene["time"], "room": gene["room"]} for task_id, gene in chromosome.items()}

    def _random_gene(self):
        return {
            "time": self.random.choice(self.time_slots),
            "room": self.random.choice(self.rooms),
        }

    def _init_population(self):
        self.population = []
        if not self.tasks:
            return
        for _ in range(self.pop_size):
            chromosome = {}
            for task_id in self.task_ids:
                if task_id in self.fixed_assignments:
                    chromosome[task_id] = dict(self.fixed_assignments[task_id])
                else:
                    chromosome[task_id] = self._random_gene()
            self.population.append(chromosome)

    def _penalty(self, chromosome):
        penalty = 0.0
        metrics = {
            "teacher_time_conflicts": 0,
            "room_time_conflicts": 0,
            "occupied_conflicts": 0,
            "student_conflict_penalty": 0.0,
            "feedback_penalty": 0.0,
            "preference_penalty": 0.0,
            "total_penalty": 0.0,
        }

        teacher_time_slots = defaultdict(set)
        room_time_slots = defaultdict(set)

        for task_id, gene in chromosome.items():
            teacher_id = self.task_teacher_map.get(task_id)
            time_slot = normalize_time_slot(gene.get("time"))
            room = _clean_text(gene.get("room"))
            key = (room, time_slot)

            if time_slot in teacher_time_slots[teacher_id]:
                penalty += 120
                metrics["teacher_time_conflicts"] += 1
            teacher_time_slots[teacher_id].add(time_slot)

            if time_slot in room_time_slots[room]:
                penalty += 100
                metrics["room_time_conflicts"] += 1
            room_time_slots[room].add(time_slot)

            if key in self.occupied_slots:
                penalty += 85
                metrics["occupied_conflicts"] += 1

            feedback_score = self.teacher_feedback.get(teacher_id, {}).get(time_slot, 0.5)
            feedback_penalty = max(0.0, 1.0 - feedback_score) * 6.0
            penalty += feedback_penalty
            metrics["feedback_penalty"] += feedback_penalty

            preferences = self.teacher_preferences.get(teacher_id, {})
            pref_penalty = 0.0
            if time_slot in preferences.get("avoid_slots", set()):
                pref_penalty += 20.0
            if time_slot in preferences.get("preferred_slots", set()):
                pref_penalty -= 5.0
            if preferences.get("avoid_friday_afternoon") and is_friday_afternoon(time_slot):
                pref_penalty += 18.0
            if preferences.get("prefer_multimedia_room") and not self.room_is_multimedia.get(room, False):
                pref_penalty += 10.0
            preferred_rooms = preferences.get("preferred_rooms", set())
            if preferred_rooms:
                if room in preferred_rooms:
                    pref_penalty -= 4.0
                else:
                    pref_penalty += 3.0

            penalty += pref_penalty
            metrics["preference_penalty"] += pref_penalty

        for (task_a, task_b), weight in self.student_conflicts.items():
            if task_a not in chromosome or task_b not in chromosome:
                continue
            if chromosome[task_a]["time"] == chromosome[task_b]["time"]:
                student_penalty = min(60.0, float(weight) * 8.0)
                penalty += student_penalty
                metrics["student_conflict_penalty"] += student_penalty

        metrics["feedback_penalty"] = round(metrics["feedback_penalty"], 2)
        metrics["preference_penalty"] = round(metrics["preference_penalty"], 2)
        metrics["student_conflict_penalty"] = round(metrics["student_conflict_penalty"], 2)
        metrics["total_penalty"] = round(penalty, 2)
        return penalty, metrics

    def _fitness(self, chromosome):
        penalty, _ = self._penalty(chromosome)
        return 1 / (1 + max(0.0, penalty))

    def _rank_population(self):
        ranked = []
        for chromosome in self.population:
            penalty, metrics = self._penalty(chromosome)
            fitness = 1 / (1 + max(0.0, penalty))
            ranked.append((fitness, chromosome, metrics))
        ranked.sort(key=lambda item: item[0], reverse=True)
        return ranked

    def _crossover(self, parent_a, parent_b):
        if len(self.task_ids) <= 1:
            return self._clone_chromosome(parent_a)
        point = self.random.randint(1, len(self.task_ids) - 1)
        child = {}
        for index, task_id in enumerate(self.task_ids):
            if task_id in self.fixed_assignments:
                child[task_id] = dict(self.fixed_assignments[task_id])
                continue
            source = parent_a if index < point else parent_b
            child[task_id] = dict(source[task_id])
        return child

    def _mutate(self, chromosome):
        if self.random.random() >= self.mutation_rate:
            return chromosome
        mutable_task_ids = [tid for tid in self.task_ids if tid not in self.fixed_assignments]
        if not mutable_task_ids:
            return chromosome

        target = self.random.choice(mutable_task_ids)
        gene = dict(chromosome[target])
        if self.random.random() < 0.5:
            gene["time"] = self.random.choice(self.time_slots)
        else:
            gene["room"] = self.random.choice(self.rooms)
        chromosome[target] = gene
        return chromosome

    def _chromosome_signature(self, chromosome):
        parts = []
        for task_id in sorted(chromosome.keys()):
            gene = chromosome[task_id]
            parts.append(f"{task_id}:{gene['time']}@{gene['room']}")
        return "|".join(parts)

    def run(self, top_n=3):
        if not self.tasks:
            return {
                "best_schedule": {},
                "best_fitness": 0.0,
                "best_metrics": {},
                "alternatives": [],
                "generations": 0,
            }

        self._init_population()
        best_chromosome = None
        best_fitness = -1.0
        best_metrics = {}
        generation_count = 0

        for generation in range(1, self.max_gen + 1):
            generation_count = generation
            ranked = self._rank_population()
            top_fitness, top_chromosome, top_metrics = ranked[0]

            if top_fitness > best_fitness:
                best_fitness = top_fitness
                best_chromosome = self._clone_chromosome(top_chromosome)
                best_metrics = dict(top_metrics)

            if (
                top_metrics.get("teacher_time_conflicts", 0) == 0
                and top_metrics.get("room_time_conflicts", 0) == 0
                and top_metrics.get("occupied_conflicts", 0) == 0
                and top_metrics.get("student_conflict_penalty", 0) <= 0
                and top_fitness >= 0.9
            ):
                break

            survivor_count = max(2, int(self.pop_size * 0.4))
            parents = [self._clone_chromosome(item[1]) for item in ranked[:survivor_count]]
            elites = parents[:2]
            new_population = list(elites)

            while len(new_population) < self.pop_size:
                parent_a = self.random.choice(parents)
                parent_b = self.random.choice(parents)
                child = self._crossover(parent_a, parent_b)
                child = self._mutate(child)
                new_population.append(child)

            self.population = new_population

        final_ranked = self._rank_population()
        alternatives = []
        seen = set()
        for fitness, chromosome, metrics in final_ranked:
            signature = self._chromosome_signature(chromosome)
            if signature in seen:
                continue
            seen.add(signature)
            alternatives.append({
                "fitness": round(float(fitness), 6),
                "metrics": metrics,
                "schedule": self._clone_chromosome(chromosome),
            })
            if len(alternatives) >= max(1, int(top_n)):
                break

        return {
            "best_schedule": best_chromosome or {},
            "best_fitness": round(float(best_fitness), 6) if best_fitness >= 0 else 0.0,
            "best_metrics": best_metrics,
            "alternatives": alternatives,
            "generations": generation_count,
        }


def conflict_pairs_from_student_courses(student_task_rows):
    conflict_map = defaultdict(int)
    student_map = defaultdict(set)

    for row in student_task_rows:
        student_id = row.get("student_id")
        task_id = row.get("task_id")
        if student_id is None or task_id is None:
            continue
        student_map[int(student_id)].add(int(task_id))

    for task_set in student_map.values():
        if len(task_set) < 2:
            continue
        for task_a, task_b in combinations(sorted(task_set), 2):
            conflict_map[(task_a, task_b)] += 1

    return dict(conflict_map)
