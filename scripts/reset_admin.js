db.getSiblingDB("shanshi").users.updateOne(
  { username: "admin" },
  { $set: { password_hash: "$2b$12$YYrEBbr30ByZDsrWKPj1lO2xs4bFJPSKnf6uRrTMYRUWLNeHp5Msi" } }
)
