package ai.datasurvive.mood
import androidx.room.*
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase
import android.widget.*

@Entity(tableName="user_preferences") data class User(@PrimaryKey val id:Long,val name:String)

@Entity(tableName="relaxation_sessions") data class Session(@PrimaryKey val id:Long,val duration:Double)
@Entity(tableName="mood_entries",foreignKeys=[ForeignKey(entity=User::class,parentColumns=["id"],childColumns=["user_id"])])
data class Entry(@PrimaryKey(autoGenerate=true) val id:Long,@ColumnInfo(name=FIELD) val text:String,val created_at:Long,val mood_score:Int,val legacy:String?,val user_id:Long)
@Dao interface LogDao {
 @Insert(onConflict=OnConflictStrategy.IGNORE) fun user(u:User)
 @Insert fun save(e:Entry)
 @Query("SELECT COUNT(*) FROM mood_entries") fun count():Int
}
@Database(entities=[Entry::class,User::class,Session::class,Streak::class],version=VERSION)
abstract class Mood:RoomDatabase(){ abstract fun log():LogDao }
val upgrade=object:Migration(1,2){
 override fun migrate(db:SupportSQLiteDatabase){ db.execSQL("ALTER TABLE mood_entries RENAME COLUMN note TO journal") }
}
class MoodActivity:android.app.Activity(){
 override fun onCreate(state:android.os.Bundle?){
  super.onCreate(state)
  val note=EditText(this).apply { hint="Mood note" }
  val save=Button(this).apply { text="Save entry" }
  setContentView(LinearLayout(this).apply { orientation=LinearLayout.VERTICAL; addView(note); addView(save) })
  save.setOnClickListener {
   val value=note.text.toString()
   Thread {
    val db=Room.databaseBuilder(applicationContext,Mood::class.java,"mood").addMigrations(*chain).build()
    try {
     val dao=db.log()
     dao.user(User(1,"Local"))
     dao.save(Entry(0,value,System.currentTimeMillis(),3,null,1))
     val total=dao.count()
     runOnUiThread { save.text="Save entry ($total saved)" }
    } finally { db.close() }
   }.start()
  }
 }
}

fun step(v:Int,column:String):Migration=object:Migration(v,v+1){
 override fun migrate(db:SupportSQLiteDatabase){
  db.execSQL("ALTER TABLE daily_streaks ADD COLUMN $column INTEGER NOT NULL DEFAULT 0")
 }
}
val chain=arrayOf<Migration>(upgrade,step(2,"archived"),step(3,"synced"),step(4,"favorite"))


