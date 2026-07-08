"""Check family registry, in report order."""

from .budget import BudgetCheck
from .contract import ContractCheck
from .distribution import DistributionCheck
from .golden import GoldenCheck

REGISTRY = {
    "contract": ContractCheck,
    "golden": GoldenCheck,
    "distribution": DistributionCheck,
    "budget": BudgetCheck,
}
