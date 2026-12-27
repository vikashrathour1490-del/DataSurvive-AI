package ai.datasurvive.mood
const val VERSION=2
const val FIELD="journal"

@androidx.room.Entity(tableName="daily_streaks") data class Streak(@androidx.room.PrimaryKey val id:Long,val days:Int)
