"""Score calculation engine for KPI system.

Cascade KPIs (Sales & Collection) use rolling sales:
- SPOs enter their own actual sales
- MO's achievement = sum of their SPOs' sales
- ASM's achievement = sum of their MOs' sales
- RSM's achievement = sum of their ASMs' sales
"""

from app.models import (
    Target, Achievement, KPIComponent, TargetCycle, User
)
from app import db


def get_leaf_cascade_kpi(kpi_id):
    """Map any cascade KPI to its corresponding so_spo leaf KPI.
    
    Each role has its own KPI id for the same concept:
    - so_spo "Sales Target Achievement" = id=1
    - mo "Sales Target Achievement" = id=8
    - asm "Sales Target Achievement" = id=20
    - rsm "Sales Target Achievement" = id=29
    
    This function finds the so_spo version so achievements can be
    looked up from leaf nodes.
    """
    kpi = db.session.get(KPIComponent, kpi_id)
    if not kpi or kpi.assignment_method != "cascade":
        return kpi_id
    
    # Already at leaf level
    if kpi.role == "so_spo":
        return kpi_id
    
    # Find the so_spo KPI with the same name
    leaf = KPIComponent.query.filter_by(
        name=kpi.name,
        role="so_spo",
        assignment_method="cascade"
    ).first()
    
    return leaf.id if leaf else kpi_id


def get_rolled_up_achievement(user_id, kpi_id, cycle_id):
    """Get the rolled-up achievement value for a cascade KPI.
    
    Recurses down the hierarchy from any manager to leaf SPOs,
    using the mapped leaf KPI id to find SPO achievements.
    """
    user = db.session.get(User, user_id)
    if not user:
        return 0.0

    # Leaf nodes (no subordinates) — return own entered achievement
    if not user.subordinates:
        leaf_kpi_id = get_leaf_cascade_kpi(kpi_id)
        achievement = Achievement.query.filter_by(
            cycle_id=cycle_id,
            kpi_component_id=leaf_kpi_id,
            user_id=user_id
        ).first()
        return achievement.achieved_value if achievement else 0.0

    # Managers — sum of direct subordinates' rolled-up values
    total = 0.0
    for sub in user.subordinates:
        total += get_rolled_up_achievement(sub.id, kpi_id, cycle_id)
    return total


def calculate_user_score(user_id, cycle_id):
    """Calculate final score for a user in a given cycle.
    
    Returns:
        dict with keys:
            - final_score: float (0-100)
            - components: list of dicts with KPI details
            - total_weight: int (should be 100)
    """
    user = db.session.get(User, user_id)
    if not user:
        return {"final_score": 0, "components": [], "total_weight": 0}

    kpis = KPIComponent.query.filter_by(role=user.role).all()
    
    components = []
    total_points = 0
    total_weight = 0

    for kpi in kpis:
        target = Target.query.filter_by(
            cycle_id=cycle_id,
            kpi_component_id=kpi.id,
            user_id=user_id
        ).first()

        if kpi.assignment_method == "boss_mark":
            achievement = Achievement.query.filter_by(
                cycle_id=cycle_id,
                kpi_component_id=kpi.id,
                user_id=user_id
            ).first()
            points = achievement.achieved_value if achievement else 0
            achieved_value = achievement.achieved_value if achievement else None
        elif kpi.assignment_method == "cascade":
            # Rolling sales: auto-calculate from subordinates
            achieved_value = get_rolled_up_achievement(user_id, kpi.id, cycle_id)
            if target and target.target_value > 0:
                raw_points = (achieved_value / target.target_value) * kpi.weight
                points = min(raw_points, kpi.weight)
            else:
                points = 0
        else:
            # admin_direct: use own entered achievement
            achievement = Achievement.query.filter_by(
                cycle_id=cycle_id,
                kpi_component_id=kpi.id,
                user_id=user_id
            ).first()
            if target and target.target_value > 0 and achievement:
                raw_points = (achievement.achieved_value / target.target_value) * kpi.weight
                points = min(raw_points, kpi.weight)
            else:
                points = 0
            achieved_value = achievement.achieved_value if achievement else None

        if target and target.target_value > 0 and achieved_value:
            achievement_pct = (achieved_value / target.target_value) * 100
        else:
            achievement_pct = 0

        total_points += points
        total_weight += kpi.weight

        components.append({
            "kpi_id": kpi.id,
            "kpi_name": kpi.name,
            "assignment_method": kpi.assignment_method,
            "weight": kpi.weight,
            "target_value": target.target_value if target else None,
            "achieved_value": achieved_value,
            "achievement_pct": round(achievement_pct, 1),
            "points": round(points, 2),
            "is_rolling": kpi.assignment_method == "cascade",
        })

    return {
        "final_score": round(total_points, 2),
        "components": components,
        "total_weight": total_weight,
    }


def calculate_team_scores(manager_id, cycle_id):
    """Calculate scores for all subordinates of a manager.
    
    Returns:
        list of dicts with user info and scores
    """
    subordinates = User.query.filter_by(parent_id=manager_id, is_active=True).all()
    
    team_scores = []
    for sub in subordinates:
        score_data = calculate_user_score(sub.id, cycle_id)
        team_scores.append({
            "user_id": sub.id,
            "user_name": sub.name,
            "role": sub.role,
            "display_role": sub.display_role,
            "geographic_path": sub.geographic_path,
            "final_score": score_data["final_score"],
        })

    # Sort by score descending
    team_scores.sort(key=lambda x: x["final_score"], reverse=True)
    return team_scores


def get_score_color(score):
    """Get color class based on score percentage."""
    if score >= 80:
        return "green"
    elif score >= 50:
        return "yellow"
    else:
        return "red"


def get_score_rating(score):
    """Get rating label based on score."""
    if score >= 90:
        return "Excellent"
    elif score >= 80:
        return "Good"
    elif score >= 70:
        return "Satisfactory"
    elif score >= 50:
        return "Needs Improvement"
    else:
        return "Poor"


def get_historical_scores(user_id, num_cycles=6):
    """Get historical scores for trend chart."""
    cycles = (
        TargetCycle.query
        .filter(TargetCycle.is_active == True)
        .order_by(TargetCycle.start_date.desc())
        .limit(num_cycles)
        .all()
    )
    cycles.reverse()  # Oldest first

    scores = []
    for cycle in cycles:
        score_data = calculate_user_score(user_id, cycle.id)
        scores.append({
            "cycle_name": cycle.name,
            "score": score_data["final_score"],
        })

    return scores
