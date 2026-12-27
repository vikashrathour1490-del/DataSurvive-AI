package ai.datasurvive.mood
const val VERSION=1
const val FIELD="note"

@androidx.room.Entity(tableName="daily_streaks") data class Streak(@androidx.room.PrimaryKey val id:Long,val days:Int)
