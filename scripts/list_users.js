db.getSiblingDB("shanshi").users.find({}, {username: 1, role: 1, display_name: 1})
