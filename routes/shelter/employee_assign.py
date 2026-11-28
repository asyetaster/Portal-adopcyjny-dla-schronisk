from flask import Flask, flash, g, redirect, request, url_for

from auth import shelter_required
from operations.shelter.AssignShelterEmployeeCommand import AssignShelterEmployeeCommand
from web import page


def register(app: Flask) -> None:
    @app.post("/panel/shelters/<int:shelter_id>/employees")
    @shelter_required(manager=True, write=True)
    @page("panel/employees/list.html", write=True)
    def panel_employee_assign(shelter_id: int, assign: AssignShelterEmployeeCommand):
        email = request.form.get("email", "").strip()
        result = assign.execute(
            actor_id=g.user["id"],
            shelter_id=shelter_id,
            email=email,
            is_manager=request.form.get("is_manager") == "1",
            base_url=request.host_url,
        )
        if result["status"] == "invited":
            flash(
                f"Na adres {email} nie ma konta w portalu. Wysłaliśmy zaproszenie "
                "do rejestracji - po założeniu konta osoba dołączy do personelu."
            )
        else:
            flash("Dodano pracownika.")
        return redirect(url_for("panel_employees", shelter_id=shelter_id), code=303)
