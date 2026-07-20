# core/scheduler.py
from typing import List
import math
import copy
from .models import Topic, StudySession

class PlanGenerator:
    # Added w3 (Depth Penalty Weight) and max_chunk_minutes
    def __init__(self, w1: float = 0.5, w2: float = 0.4, w3: float = 1.5,
                 base_break: int = 5, k1: float = 1.5, k2: int = 15, 
                 long_break_interval: int = 90, max_chunk_minutes: int = 60):
        self.w1 = w1
        self.w2 = w2
        self.w3 = w3
        self.base_break = base_break
        self.k1 = k1
        self.k2 = k2
        self.long_break_interval = long_break_interval
        self.max_chunk_minutes = max_chunk_minutes

    def _chunk_topics(self, topics: List[Topic]) -> List[Topic]:
        """Splits long topics into manageable chunks before scheduling."""
        chunked_list = []
        for topic in topics:
            if topic.planned_minutes <= self.max_chunk_minutes:
                chunked_list.append(topic)
                continue
                
            # Calculate how many chunks are needed
            num_chunks = math.ceil(topic.planned_minutes / self.max_chunk_minutes)
            mins_per_chunk = math.ceil(topic.planned_minutes / num_chunks)
            
            for i in range(num_chunks):
                chunk = copy.deepcopy(topic)
                chunk.name = f"{topic.name} (Part {i+1}/{num_chunks})"
                chunk.planned_minutes = mins_per_chunk
                chunked_list.append(chunk)
                
        return chunked_list

    def _relatedness(self, t1: Topic, t2: Topic) -> float:
        set1, set2 = set(t1.tags), set(t2.tags)
        if not set1 and not set2: return 0.0
        return len(set1.intersection(set2)) / len(set1.union(set2))

    def _fatigue_clash(self, t1: Topic, t2: Topic) -> float:
        t1_weight = (t1.difficulty / 5.0) * (t1.planned_minutes / 120.0)
        t2_weight = (t2.difficulty / 5.0) * (t2.planned_minutes / 120.0)
        return t1_weight * t2_weight
    def _greedy_order(self, topics: List[Topic]) -> List[Topic]:
        if not topics: return []
        
        # "Eat the frog": Lock the hardest task at index 0
        unplaced = sorted(topics, key=lambda x: x.difficulty, reverse=True)
        order = [unplaced.pop(0)]

        while unplaced:
            best_score = -float('inf')
            best_topic = None
            
            for candidate in unplaced:
                rel_score = self.w1 * self._relatedness(order[-1], candidate)
                clash_score = self.w2 * self._fatigue_clash(order[-1], candidate)
                
                # Removed depth penalty here. Greedy shouldn't worry about global depth.
                score = rel_score - clash_score 
                
                if score > best_score:
                    best_score = score
                    best_topic = candidate
                    
            order.append(best_topic)
            unplaced.remove(best_topic)
            
        return order

    def _two_opt_polish(self, order: List[Topic]) -> List[Topic]:
        improved = True
        best_order = order[:]
        N = len(best_order)
        
        def calculate_total_score(seq: List[Topic]) -> float:
            total = 0
            for i in range(len(seq) - 1):
                total += self.w1 * self._relatedness(seq[i], seq[i+1])
                total -= self.w2 * self._fatigue_clash(seq[i], seq[i+1])
            
            # Global depth penalty applied here, where the optimizer can see the whole board
            for i, task in enumerate(seq):
                total -= self.w3 * (task.difficulty / 5.0) * (i / N)
            return total

        best_score = calculate_total_score(best_order)

        while improved:
            improved = False
            # Test swapping every possible pair (leaving index 0 locked as the frog)
            for i in range(1, len(best_order)):
                for j in range(i + 1, len(best_order)):
                    new_order = best_order[:]
                    
                    # Direct element swap instead of a TSP segment reversal
                    new_order[i], new_order[j] = new_order[j], new_order[i]
                    
                    new_score = calculate_total_score(new_order)
                    
                    if new_score > best_score:
                        best_score = new_score
                        best_order = new_order
                        improved = True
                        
        return best_order

    def generate_schedule(self, topics: List[Topic]) -> List[StudySession]:
        if not topics: return []
        
        # Step 1: Pre-process (Chunking)
        chunked_topics = self._chunk_topics(topics)
        
        # Step 2: Optimize Order
        ordered_topics = self._two_opt_polish(self._greedy_order(chunked_topics))
        
        # Step 3: Assign Breaks
        sessions = []
        cumulative_minutes = 0

        for idx, topic in enumerate(ordered_topics):
            cumulative_minutes += topic.planned_minutes
            
            break_mins = self.base_break + (self.k1 * topic.difficulty)
            break_mins += self.k2 * math.floor(cumulative_minutes / self.long_break_interval)
            
            if idx == len(ordered_topics) - 1:
                break_mins = 0
                
            sessions.append(StudySession(
                topic_id=topic.id or 0,
                order_index=idx,
                planned_minutes=topic.planned_minutes,
                break_after_minutes=int(break_mins)
            ))
            
            if break_mins >= self.k2:
                cumulative_minutes = 0
                
        return sessions