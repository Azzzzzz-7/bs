import random

TIME_SLOTS = [
    f"{d} {s}" for d in ["Mon", "Tue", "Wed", "Thu", "Fri"]
    for s in ["1-2", "3-4", "5-6", "7-8"]
]
ROOMS = ["A101", "A102", "A103", "B201", "B202", "C301", "C302", "D401"]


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
            for t in self.tasks:
                chromosome[t['id']] = {
                    'time': random.choice(TIME_SLOTS),
                    'room': random.choice(ROOMS)
                }
            self.population.append(chromosome)

    def calculate_fitness(self, chromosome):
        conflicts = 0
        teacher_times = {}
        room_times = {}

        for tid, gene in chromosome.items():
            task = next(t for t in self.tasks if t['id'] == tid)
            teacher = task['teacher_id']
            time = gene['time']
            room = gene['room']

            if teacher not in teacher_times:
                teacher_times[teacher] = set()
            if time in teacher_times[teacher]:
                conflicts += 1
            else:
                teacher_times[teacher].add(time)

            if room not in room_times:
                room_times[room] = set()
            if time in room_times[room]:
                conflicts += 1
            else:
                room_times[room].add(time)

        return 1 / (conflicts + 1)

    def select(self):
        ranked = sorted(self.population, key=self.calculate_fitness, reverse=True)
        return ranked[: int(self.pop_size * 0.5)]

    def crossover(self, parent1, parent2):
        child = {}
        ids = [t['id'] for t in self.tasks]
        point = random.randint(1, len(ids) - 1)
        for i, tid in enumerate(ids):
            if i < point:
                child[tid] = parent1[tid]
            else:
                child[tid] = parent2[tid]
        return child

    def mutate(self, chromosome):
        if random.random() < self.mutation_rate:
            target_tid = random.choice([t['id'] for t in self.tasks])
            chromosome[target_tid] = {
                'time': random.choice(TIME_SLOTS),
                'room': random.choice(ROOMS)
            }
        return chromosome

    def run(self):
        self.init_population()
        best_chromosome = None
        best_fitness = 0

        for gen in range(self.max_gen):
            current_best = max(self.population, key=self.calculate_fitness)
            current_fit = self.calculate_fitness(current_best)

            if current_fit > best_fitness:
                best_fitness = current_fit
                best_chromosome = current_best

            if best_fitness >= 0.999:
                break

            parents = self.select()
            new_pop = list(parents)
            while len(new_pop) < self.pop_size:
                p1 = random.choice(parents)
                p2 = random.choice(parents)
                child = self.crossover(p1, p2)
                child = self.mutate(child)
                new_pop.append(child)
            self.population = new_pop

        return best_chromosome
