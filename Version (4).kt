package ai.datasurvive.mood
const val VERSION=5
const val FIELD="journal"
@androidx.room.Entity(tableName="daily_streaks") data class Streak(@androidx.room.PrimaryKey val id:Long,val days:Int,@androidx.room.ColumnInfo(defaultValue="0") val archived:Int=0,@androidx.room.ColumnInfo(defaultValue="0") val synced:Int=0,@androidx.room.ColumnInfo(defaultValue="0") val favorite:Int=0)
