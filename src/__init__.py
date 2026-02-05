"""
Orchestr - Task Allocation System

Main modules for auction-based task allocation with optimization.
"""

__version__ = '1.0.0'

from .auction import DynamicAuction
from .decomposer import TaskDecomposer
from .task_ranking import TaskRanker
from .task_grouping import TaskGrouper
from .teams_db import TeamsDatabase

__all__ = [
    'DynamicAuction',
    'TaskDecomposer',
    'TaskRanker',
    'TaskGrouper',
    'TeamsDatabase',
]
