import asyncio
from app.core.db import get_db, init_db

async def main():
    await init_db()
    db_gen = get_db()
    db = await db_gen.__anext__()
    row = await db.execute('SELECT COUNT(*) as cnt FROM profiles')
    count = (await row.fetchone())['cnt']
    print(f'Total profiles: {count}')
    
    # Create a test profile
    import uuid
    profile_id = f'test-profile-{uuid.uuid4().hex[:8]}'
    owner_id = 'u-admin-001'
    await db.execute('''
        INSERT OR REPLACE INTO profiles (id, owner_id, name, age, sex, height_cm, weight_kg, chronic, allergens, preferences)
        VALUES (?,?,?,?,?,?,?,?,?,?)
    ''', (profile_id, owner_id, '测试用户', 30, 'male', 170, 70, '[]', '[]', '{}'))
    await db.commit()
    print(f'Created profile: {profile_id}')
    
    await db.close()

asyncio.run(main())
